"""Synthetic fixtures only. No external servers, credentials or model required."""

import json
from pathlib import Path
from threading import Thread

import httpx
import pytest
from pydantic import ValidationError

from tracelens.lab.contract import Manifest, Project, Rule, Suite
from tracelens.lab.demo import Handler, ThreadingHTTPServer
from tracelens.lab.planning import Proposal, Review, extract, plan
from tracelens.lab.runner import execute, probe, quote
from tracelens.lab.scoring import evaluate, score
from tracelens.lab.synapse import synapse


def project(name="shopping"):
    return Project.model_validate_json(
        (Path(__file__).parents[1] / "examples" / "lab" / f"{name}.json").read_bytes()
    )


def shop():
    p = project()
    p.boundary = None
    return p


def response(item="E"):
    return httpx.Response(200, json={"answer": {"products": [item]}})


def test_common_format():
    old = synapse("v2", "v3")
    assert old["outcomes"] == {"stable": 8, "new_failure": 2, "persistent": 2}
    assert synapse("v3", "v4")["outcomes"]["fixed"] == 4
    with pytest.raises(ValueError):
        synapse("v2", "v2")
    p = shop()
    s = plan(p)
    new = score(p, s, execute(p, s, httpx.MockTransport(lambda req: response())))
    assert new["changes"][0].keys() == old["changes"][0].keys()


@pytest.mark.parametrize("bad", ["target", "case", "rules", "catalog", "currency"])
def test_invalid_config(bad):
    p = project().model_dump()
    if bad == "target":
        p["targets"][1]["id"] = "base"
    if bad == "case":
        p["cases"] *= 2
    if bad == "rules":
        p["cases"][0]["turns"][1]["rules"] = ["missing"]
    if bad == "catalog":
        p["catalog"] = {}
    if bad == "currency":
        p["currency"] = "EUR"
    with pytest.raises(ValidationError):
        Project.model_validate(p)


@pytest.mark.parametrize(
    "url",
    [
        "http://example.org",
        "https://u:p@example.org",
        "https://example.org/?key=x",
        "https://example.org/#token",
        "http://127.0.0.1:8000",
    ],
)
def test_destination(url):
    p = project().model_dump()
    p["targets"][0].update(url=url, local=False)
    with pytest.raises(ValidationError):
        Project.model_validate(p)


def test_edges_and_freeze():
    p = project()
    s = plan(p)
    assert [c.turns[0].limit for c in s.cases] == [500, 499, 500, 501]
    assert quote(p, s)["planned_calls"] == 12
    loaded = Suite.model_validate_json(s.model_dump_json())
    loaded.validate_for(p)
    loaded.cases[0].turns[0].prompt = "tampered"
    with pytest.raises(ValueError):
        execute(p, loaded)
    p.catalog["A"] = 123
    with pytest.raises(ValueError):
        s.validate_for(p)


def test_generation_repair_and_review():
    attempts = iter(["Show me another $500 one.", "Another?", "Something different?"])

    def model(task, data, schema):
        if schema == Proposal:
            return schema(
                category="context",
                prompts=["Laptop under $500", next(attempts), "Now $700 please"],
            )
        assert data["proposal"][0] == "Laptop up to $500"
        return Review(equivalent=data["proposal"][1] != "Another?", reason="review")

    s = plan(shop(), 1, model)
    assert s.generation["accepted"] == 1
    assert s.cases[-1].turns[1].prompt == "Something different?"
    assert s.cases[-1].turns[-1].limit == 700


def test_generation_dedup_and_bounded_failure():
    p = shop()
    calls = []

    def duplicate(task, data, schema):
        calls.append(task)
        return Proposal(
            category="context", prompts=[t.prompt.upper() for t in p.cases[0].turns]
        )

    s = plan(p, 1, duplicate)
    assert len(calls) == 3 and s.generation["accepted"] == 0 and len(s.cases) == 1
    assert "Duplicate" in s.generation["rejected"][0]["problem"]


def test_extraction_and_no_seeds():
    def draft(task, data, schema):
        return schema(
            proposals=[
                dict(quote="two charges", behavior="Route duplicate charges"),
                dict(quote="invented", behavior="Refund"),
            ]
        )

    result = extract("Report two charges", draft)
    assert result["review_required"] and len(result["proposals"]) == 1
    assert result["proposals"][0]["kind"] == "explore"
    p = project("support")
    p.cases = []

    def propose(task, data, schema):
        if schema == Proposal:
            return schema(category="context", prompts=["Double charge?"])
        return schema(equivalent=True, reason="yes")

    s = plan(p, 1, propose)
    assert s.generation["uncovered"] == ["reset"]
    assert s.cases[0].turns[0].rules == ["duplicate"]


def test_history_isolation_repeats_and_alternation():
    p = shop()
    p.repeats = 2
    s = plan(p)
    sessions = {}
    order = []

    def serve(req):
        data = json.loads(req.content)
        assert "cookie" not in req.headers
        name = req.url.path
        order.append(name)
        assert sessions.setdefault(data["conversation"], name) == name
        item = "E" if name == "/base" else "B"
        assert all(
            item in x["content"] for x in data["history"] if x["role"] == "assistant"
        )
        r = response(item)
        r.headers["set-cookie"] = "state=test"
        return r

    run = execute(p, s, httpx.MockTransport(serve))
    assert (
        len(sessions) == 4
        and order == ["/base", "/candidate"] * 3 + ["/candidate", "/base"] * 3
    )
    assert score(p, s, run)["outcomes"] == {"new_failure": 4, "stable": 2}


@pytest.mark.parametrize("budget", ["calls", "cost"])
def test_stop_and_report_missing(budget):
    p = shop()
    if budget == "calls":
        p.max_calls = 2
    else:
        p.max_cost = 0.2
        for t in p.targets:
            t.cost_per_call = 0.1
    s = plan(p)
    run = execute(p, s, httpx.MockTransport(lambda req: response()))
    assert run.state == "interrupted" and len(run.observations) == 2
    result = score(p, s, run)
    assert result["outcomes"] == {"stable": 1, "error": 2}
    assert result["scored_pairs"] == 1


def test_retry_safety():
    p = shop()
    p.retries = 2
    p.targets[0].retry_safe = True
    s = plan(p)

    def timeout(req):
        raise httpx.ReadTimeout("no answer")

    run = execute(p, s, httpx.MockTransport(timeout))
    assert [o.attempt for o in run.observations] == [1, 2, 3, 1]
    assert score(p, s, run)["outcomes"] == {"error": 3}


@pytest.mark.parametrize(
    ("code", "error"), [(302, "http_302"), (200, "invalid_response"), (403, "http_403")]
)
def test_bad_responses(code, error):
    p = shop()
    s = plan(p)

    def bad(req):
        assert req.url.host == "127.0.0.1"
        return httpx.Response(
            code, headers={"Location": "https://example.org"}, content=b"broken"
        )

    run = execute(p, s, httpx.MockTransport(bad))
    assert [o.error for o in run.observations] == [error, error]


def test_credentials_not_saved(monkeypatch):
    p = shop()
    p.targets[0].token_env = "TEST_LOCAL_KEY"
    monkeypatch.delenv("TEST_LOCAL_KEY", raising=False)
    s = plan(p)
    with pytest.raises(ValueError):
        execute(p, s)
    monkeypatch.setenv("TEST_LOCAL_KEY", "private-example-value")

    def echo(req):
        assert ("authorization" in req.headers) == (req.url.path == "/base")
        return response("private-example-value")

    run = execute(p, s, httpx.MockTransport(echo))
    assert "private-example-value" not in run.model_dump_json()
    assert run.observations[0].error == "sensitive_response"


@pytest.mark.parametrize(
    ("kind", "reference", "answer", "ok"),
    [
        ("exact", "billing", "access", False),
        ("exact", 1, True, False),
        ("numeric", 1, 1.1, True),
        ("numeric", 1, 1.2, False),
        ("member", ["A", "B"], "B", True),
        ("schema", {"type": "object", "required": ["id"]}, {}, False),
        ("schema", {"type": "object", "required": ["id"]}, {"id": "ok"}, True),
    ],
)
def test_rules(kind, reference, answer, ok):
    rule = Rule(
        id="rule",
        source="test",
        description="trusted",
        kind=kind,
        expected=reference,
        tolerance=0.1,
    )
    assert evaluate(rule, answer, None, None)[0] == ("pass" if ok else "fail")


@pytest.mark.parametrize(
    ("items", "status"),
    [([], "fail"), (["?"], "fail"), (["A", "B"], "fail"), (["E"], "pass")],
)
def test_catalog(items, status):
    p = shop()
    assert evaluate(p.rules[0], {"products": items}, 500, p)[0] == status


@pytest.mark.parametrize("style", ["consistent", "order", "fabricated", "unknown"])
def test_blind_rubric(style):
    p = project("support")
    p.rules[0].kind = "rubric"
    p.rules[1].kind = "explore"
    s = plan(p)

    def serve(req):
        text = "billing" if "base" in req.url.path else "access"
        return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})

    run = execute(p, s, httpx.MockTransport(serve))
    orders = []

    def judge(task, data, schema):
        orders.append(data["first"])

        def label(key):
            text = data[key]
            vote = "pass" if text == "billing" else "fail"
            if style == "order":
                vote = "pass" if key == "first" else "fail"
            if style == "unknown":
                vote = "uncertain"
            return dict(label=vote, quote="fiction" if style == "fabricated" else text)

        return schema(first=label("first"), second=label("second"))

    result = score(p, s, run, True, judge)
    assert orders == ["billing", "access"]
    assert result["outcomes"] == {"review": 1, "unscored": 1}
    assert ("Advisory fail" in result["changes"][0]["candidate"]["reason"]) == (
        style == "consistent"
    )


@pytest.mark.parametrize("name", ["shopping", "support"])
def test_live_http_and_offline_replay(name):
    p = project(name)
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        for t in p.targets:
            t.url = t.url.replace("8765", str(server.server_port))
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            assert set(probe(p).values()) == {204}
            s = plan(p)
            run = execute(p, s)
        finally:
            server.shutdown()
    replay = Manifest.model_validate_json(run.model_dump_json())
    result = score(p, s, replay)
    assert result == score(p, s, run)
    assert result["outcomes"]["new_failure"] == (5 if name == "shopping" else 1)
    replay.observations.append(replay.observations[0])
    with pytest.raises(ValueError):
        score(p, s, replay)
    run.targets = run.targets[::-1]
    with pytest.raises(ValueError):
        score(p, s, run)


def test_published_qwen_recording():
    path = Path(__file__).parents[1] / "examples/lab/recording"
    s = Suite.model_validate_json((path / "suite.json").read_bytes())
    run = Manifest.model_validate_json((path / "manifest.json").read_bytes())
    p = project("ollama")
    result = score(p, s, run)
    assert result["outcomes"] == {"stable": 3, "new_failure": 1}
    change = next(c for c in result["changes"] if c["outcome"] == "new_failure")
    assert change["candidate"]["case"] == "variant-3"
    assert change["candidate"]["observed"] == "access"
    p.targets[0].system = "changed"
    with pytest.raises(ValueError):
        score(p, s, run)


def test_current_message_session():
    p = shop()
    for t in p.targets:
        t.input_mode = "message"
    s = plan(p)

    def answer(req):
        data = json.loads(req.content)
        assert isinstance(data["history"], str) and data["conversation"]
        return response()

    assert len(execute(p, s, httpx.MockTransport(answer)).observations) == 6
    p.targets[0].session = None
    with pytest.raises(ValueError):
        plan(p)


def test_missing_numeric_field_and_incomplete_context():
    p = shop()
    p.rules = [
        Rule(
            id="budget",
            source="trusted",
            description="Score",
            kind="numeric",
            field="points",
            expected=8,
        )
    ]
    s = plan(p)

    def handler(req):
        return httpx.Response(
            200, json={"answer": {"points": 8} if req.url.path == "/base" else {}}
        )

    run = execute(p, s, httpx.MockTransport(handler))
    assert score(p, s, run)["outcomes"] == {"new_failure": 3}
    run.observations.pop(0)
    with pytest.raises(ValueError):
        score(p, s, run)


def test_successful_retry_counted_once():
    p = shop()
    p.targets[0].retry_safe = True
    p.retries = 1
    s = plan(p)
    calls = []

    def handler(req):
        calls.append(req.url.path)
        if len(calls) == 1:
            return httpx.Response(503)
        return response()

    run = execute(p, s, httpx.MockTransport(handler))
    result = score(p, s, run)
    assert len(calls) == 7
    assert result["outcomes"] == {"stable": 3}
    assert result["metrics"]["base"]["errors"] == 1

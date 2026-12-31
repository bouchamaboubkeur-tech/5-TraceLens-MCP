"""Sequential paired execution with isolated histories and bounded attempts."""

import json
import os
from decimal import Decimal
from time import perf_counter

import httpx

from ..verify import safe
from .contract import Manifest, Observation, digest, read_field


def credentials(p):
    keys = {t.id: os.environ.get(t.token_env) for t in p.targets if t.token_env}
    if any(not v for v in keys.values()):
        raise ValueError("Missing target credential")
    return keys


def probe(p):
    """HEAD only. Even a 405 means that the configured server responded."""
    with httpx.Client(
        timeout=p.timeout, follow_redirects=False, trust_env=False
    ) as client:
        statuses = {}
        for t in p.targets:
            client.cookies.clear()
            statuses[t.id] = client.head(t.url).status_code
        return statuses


def quote(p, s):
    s.validate_for(p)
    calls = sum(len(c.turns) for c in s.cases) * p.repeats
    attempts = [calls * (1 + p.retries * int(t.retry_safe)) for t in p.targets]
    return dict(
        planned_calls=2 * calls,
        maximum_attempts=sum(attempts),
        max_calls=p.max_calls,
        estimated_ceiling=sum(t.cost_per_call * n for t, n in zip(p.targets, attempts)),
        max_cost=p.max_cost,
        targets=[t.id for t in p.targets],
    )


def request(client, t, history, session, keys):
    client.cookies.clear()
    payload = {
        t.request: history if t.input_mode == "history" else history[-1]["content"]
    }
    if t.model:
        payload["model"] = t.model
    if t.session:
        payload[t.session] = session
    headers = {"Authorization": "Bearer " + keys[t.id]} if t.id in keys else {}
    with client.stream("POST", t.url, json=payload, headers=headers) as res:
        if not res.is_success:
            return {"error": f"http_{res.status_code}"}
        body = bytearray()
        for part in res.iter_bytes():
            if len(body) + len(part) > 1_000_000:
                return {"error": "oversize"}
            body.extend(part)
        data = json.loads(body)
        value = read_field(data, t.response)
        if value is None:
            raise ValueError("Empty response")
        raw = json.dumps(value, ensure_ascii=False, allow_nan=False)
        if (
            any(k in raw or k in str(value) for k in keys.values())
            or safe(raw) != raw
            or any(
                x in raw.lower()
                for x in ('"password":', '"api_key":', '"token":', '"authorization":')
            )
        ):
            return {"error": "sensitive_response"}
        try:
            tokens = read_field(data, t.usage) if t.usage else None
        except (KeyError, IndexError):
            tokens = None
        if tokens is not None and (type(tokens) is not int or tokens < 0):
            raise ValueError("Invalid usage")
        return {"answer": value, "tokens": tokens}


def execute(p, s, transport=None, save=None, *, resume=None, checkpoint=None):
    s.validate_for(p)
    keys = credentials(p)
    run = Manifest(
        experiment=s.experiment,
        suite=s.checksum,
        targets=tuple(t.id for t in p.targets),
        target_digest=digest([t.model_dump() for t in p.targets]),
        state="running",
    )
    if resume is not None:
        from .scoring import score

        score(p, s, resume)
        run = resume
        run.state = "running"
    spent = sum((Decimal(str(row.cost)) for row in run.observations), Decimal(0))
    recorded = {(r.target, r.case, r.repeat, r.turn): r for r in run.observations}
    if checkpoint:
        checkpoint(run)
    try:
        with httpx.Client(
            timeout=p.timeout,
            follow_redirects=False,
            trust_env=False,
            transport=transport,
        ) as client:
            for idx, case in enumerate(s.cases):
                for rep in range(1, p.repeats + 1):
                    targets = (
                        p.targets if (idx * p.repeats + rep) % 2 else p.targets[::-1]
                    )
                    histories = {
                        t.id: [dict(role="system", content=t.system)]
                        if t.system
                        else []
                        for t in targets
                    }
                    sessions = {
                        t.id: digest([run.run, case.id, rep, t.id])[:32]
                        for t in targets
                    }
                    blocked = set()
                    for n, turn in enumerate(case.turns, 1):
                        for t in targets:
                            if t.id in blocked:
                                continue
                            history = histories[t.id]
                            history.append(dict(role="user", content=turn.prompt))
                            previous = recorded.get((t.id, case.id, rep, n))
                            if previous:
                                if previous.error:
                                    blocked.add(t.id)
                                else:
                                    answer = previous.answer
                                    history.append(
                                        dict(
                                            role="assistant",
                                            content=answer
                                            if isinstance(answer, str)
                                            else json.dumps(answer),
                                        )
                                    )
                                continue
                            for attempt in range(
                                1, 2 + (p.retries if t.retry_safe else 0)
                            ):
                                cost = Decimal(str(t.cost_per_call))
                                if len(
                                    run.observations
                                ) >= p.max_calls or spent + cost > Decimal(
                                    str(p.max_cost)
                                ):
                                    run.state = "interrupted"
                                    return run
                                spent += cost
                                # Reserve before dispatch. An ambiguous attempt is never silently repeated.
                                if checkpoint:
                                    pending = Observation(
                                        target=t.id,
                                        case=case.id,
                                        repeat=rep,
                                        turn=n,
                                        attempt=attempt,
                                        ms=0,
                                        cost=t.cost_per_call,
                                        error="unconfirmed",
                                    )
                                    run.observations.append(pending)
                                    checkpoint(run)
                                start = perf_counter()
                                try:
                                    result = request(
                                        client, t, history, sessions[t.id], keys
                                    )
                                except httpx.TimeoutException:
                                    result = {"error": "timeout"}
                                except httpx.HTTPError:
                                    result = {"error": "transport"}
                                except (
                                    ValueError,
                                    TypeError,
                                    KeyError,
                                    IndexError,
                                    RecursionError,
                                ):
                                    result = {"error": "invalid_response"}
                                obs = Observation(
                                    target=t.id,
                                    case=case.id,
                                    repeat=rep,
                                    turn=n,
                                    attempt=attempt,
                                    ms=round((perf_counter() - start) * 1000, 3),
                                    cost=t.cost_per_call,
                                    **result,
                                )
                                if checkpoint:
                                    run.observations[-1] = obs
                                    checkpoint(run)
                                else:
                                    run.observations.append(obs)
                                if not obs.error:
                                    content = (
                                        obs.answer
                                        if isinstance(obs.answer, str)
                                        else json.dumps(obs.answer)
                                    )
                                    history.append(
                                        dict(role="assistant", content=content)
                                    )
                                    break
                                if obs.error not in {
                                    "timeout",
                                    "transport",
                                    "http_429",
                                    "http_502",
                                    "http_503",
                                    "http_504",
                                }:
                                    break
                            if obs.error:
                                blocked.add(t.id)
        run.state = "completed"
        return run
    except BaseException:
        run.state = "interrupted"
        raise
    finally:
        if checkpoint:
            checkpoint(run)
        if save:
            save(run)

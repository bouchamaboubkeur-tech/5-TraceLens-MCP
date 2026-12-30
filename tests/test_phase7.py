import json

import pytest

from evaluation.groq_eval import WARM, payload
from evaluation.phase7 import fingerprint, schedule
from evaluation.phase7_collect import fill
from evaluation.phase7_summary import cost, stats


def test_paired_schedule():
    left = list(schedule("qwen"))
    assert left == list(schedule("groq"))
    assert len(left) == 54
    for i in (2, 3):
        subset = [c for c, n in left if n == i]
        assert len(subset) == 12 and len({c.family for c in subset}) == 6
    assert len(list(schedule("rules"))) == 30


def test_eval_only():
    with pytest.raises(ValueError):
        payload(
            [{"role": "user", "content": json.dumps({"question": "unapproved"})}],
            {"ready": None},
        )
    body = payload(WARM, {"ready": None})
    assert body["response_format"]["json_schema"]["strict"]
    assert not body["include_reasoning"]
    assert fingerprint(WARM, {"a": 1}) != fingerprint(WARM, {"b": 1})


def test_never_replace_a_model_answer():
    original = dict(
        variant="groq", id="case", attempt=1, usage=[{"input_id": "x"}], http_status=429
    )
    answer = dict(original, http_status=200)
    assert fill([original], [answer]) == [answer]
    assert original["http_status"] == 429
    for replacement in [answer, dict(answer, usage=[{"input_id": "other"}])]:
        with pytest.raises(ValueError):
            fill([original], [answer, replacement])
    with pytest.raises(ValueError):
        fill([original], [dict(answer, usage=[{"input_id": "other"}])])


def test_cost_and_nearest_rank():
    assert stats(range(1, 21)) == [10.5, 19]
    row = {
        "variant": "groq",
        "usage": [dict(input=1000000, output=1000000, cached=500000, model="x")],
    }
    assert cost([row])["groq_usd"] == 0.96

"""Evaluation-only Groq adapter. No client in the application runtime."""

import json
import time

import httpx

from .fresh import FRESH
from .scenarios import cases

MODEL = "openai/gpt-oss-120b"
ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
WARM = [{"role": "user", "content": "Choose ready."}]


def payload(messages, options):
    if messages != WARM:
        packet = json.loads(messages[-1]["content"])
        allowed = {c.question for c in cases("blind")} | {c.question for c in FRESH}
        valid = set(packet) == {"question", "decision", "actions", "summary"}
        if packet.get("question") in {c.question for c in FRESH}:
            valid |= set(packet) == {"question", "actions"}
        if (
            packet.get("question") not in allowed
            or not valid
            or list(options) != packet["actions"]
        ):
            raise ValueError("Only frozen synthetic evaluations are permitted")
    return dict(
        model=MODEL,
        messages=messages,
        temperature=0,
        reasoning_effort="low",
        include_reasoning=False,
        max_completion_tokens=512,
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "diagnostic_choice",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {"choice": {"type": "string", "enum": list(options)}},
                    "required": ["choice"],
                    "additionalProperties": False,
                },
            },
        },
    )


class Groq:
    def __init__(self, key):
        if not key:
            raise ValueError("Set GROQ_API_KEY for the evaluation process")
        self.key = key
        self.last_status = None
        self.delay = 0

    async def __call__(self, messages, options):
        self.last_status = None
        body = payload(messages, options)
        start = time.perf_counter_ns()
        async with httpx.AsyncClient(timeout=45, trust_env=False) as client:
            response = await client.post(
                ENDPOINT, headers={"Authorization": "Bearer " + self.key}, json=body
            )
        self.last_status = response.status_code
        if response.status_code == 429:
            self.delay = float(response.headers.get("retry-after", "60"))
        response.raise_for_status()
        data = response.json()
        msg = data["choices"][0]["message"]
        usage = data["usage"]
        return dict(
            model=data["model"],
            message={"content": msg.get("content") or ""},
            prompt_eval_count=usage["prompt_tokens"],
            eval_count=usage["completion_tokens"],
            cached=usage.get("prompt_tokens_details", {}).get("cached_tokens", 0),
            total_duration=time.perf_counter_ns() - start,
        )

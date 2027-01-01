"""Frozen provider comparison. Only fixed synthetic planner packets may leave this process."""

import argparse
import asyncio
import hashlib
import json
import os
import time
from pathlib import Path

import httpx

from evaluation.phase16_cases import OUT, OUTCOME, cases, fixture
from tracelens.agent import qwen
from tracelens.lab import investigate as agent
from tracelens.lab.evidence import open_evidence

IDENTITY = {
    "before": "fbb66984926272cc36a461c3f51db78de6bd6e670e9edd690737bb4f230c2f29",
    "after": "585d984d39973b6977063adb5bd12dbe7812e56634de85a3e8aea713ade6d863",
}
MODEL = "openai/gpt-oss-120b"
ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"


def check_source(arm):
    if hashlib.sha256(Path(agent.__file__).read_bytes()).hexdigest() != IDENTITY[arm]:
        raise ValueError("Select the frozen source archive on PYTHONPATH")


class Provider:
    def __init__(self, name, key, item):
        self.name = name
        self.key = key
        self.item = item
        self.meta = {"status": "no_response", "raw": None, "input": 0, "output": 0}

    async def __call__(self, messages, options):
        start = time.perf_counter()
        self.meta["packet"] = hashlib.sha256(
            json.dumps([messages, options], sort_keys=True).encode()
        ).hexdigest()
        try:
            if self.name == "qwen":
                reply = await qwen(messages, options)
                self.meta.update(
                    input=reply["prompt_eval_count"],
                    output=reply["eval_count"],
                    model=reply["model"],
                )
            else:
                reply = await self.groq(messages, options)
            choice = json.loads(reply["message"]["content"])["choice"]
            if choice not in options:
                raise ValueError("Out of menu")
            self.meta.update(raw=choice, status="ok")
            return reply
        except httpx.HTTPStatusError as exc:
            self.meta["status"] = str(exc.response.status_code)
            self.meta["retry_after"] = exc.response.headers.get("retry-after", "")
            raise
        except (KeyError, IndexError, ValueError, TypeError):
            self.meta["status"] = "invalid"
            raise
        except httpx.HTTPError as exc:
            self.meta["status"] = type(exc).__name__
            raise
        finally:
            self.meta["ms"] = round(1000 * (time.perf_counter() - start), 2)

    async def groq(self, messages, options):
        packet = json.loads(messages[-1]["content"])
        if (
            len(messages) != 2
            or self.item not in list(cases())
            or packet["question"] != self.item["question"]
            or packet["requirements"] != [self.item["domain"]]
            or set(packet) - {"question", "requirements", "available_plans", "outcomes"}
            or packet["outcomes"] != {OUTCOME[self.item["condition"]]: 1}
        ):
            raise ValueError("Non-reserved input")
        return await self._send_groq(messages, options)

    async def _send_groq(self, messages, options):
        body = dict(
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
                        "properties": {
                            "choice": {"type": "string", "enum": list(options)}
                        },
                        "required": ["choice"],
                        "additionalProperties": False,
                    },
                },
            },
        )
        async with httpx.AsyncClient(timeout=40, trust_env=False) as client:
            res = await client.post(
                ENDPOINT, headers={"Authorization": "Bearer " + self.key}, json=body
            )
        res.raise_for_status()
        data = res.json()
        self.meta.update(
            input=data["usage"]["prompt_tokens"],
            output=data["usage"]["completion_tokens"],
            model=data["model"],
        )
        return {"message": {"content": data["choices"][0]["message"]["content"]}}


async def main(arm, folder, key, providers, retry):
    check_source(arm)
    await run_trials(arm, folder, key, providers, retry, cases, fixture, Provider)


async def run_trials(
    arm, folder, key, providers, retry, inventory, build, adapter, interval=6.1
):
    if "groq" in providers and not key:
        raise ValueError("Set GROQ_API_KEY for this evaluation")
    folder.mkdir(parents=True, exist_ok=True)
    next_request = 0
    items = list(inventory())
    if arm == "after":
        items.reverse()
    for item in items:
        pending = []
        for name in providers:
            path = folder / f"{name}.jsonl"
            previous = (
                [json.loads(line) for line in path.read_text().splitlines()]
                if path.exists()
                else []
            )
            history = [r for r in previous if r["id"] == item["id"]]
            if history and (
                not retry or history[-1]["status"] == "ok" or len(history) >= 3
            ):
                continue
            pending.append((name, path, history))
        if not pending:
            continue
        data, d, change = build(item)
        async with open_evidence(data) as host:
            if item["index"] % 2:
                pending.reverse()
            for name, path, history in pending:
                if name == "groq":
                    await asyncio.sleep(max(0, next_request - time.monotonic()))
                host.trace.clear()
                provider = adapter(name, key, item)
                started = time.perf_counter()
                report = await agent.investigate(host, data, item["question"], provider)
                elapsed = round((time.perf_counter() - started) * 1000, 2)
                if name == "groq":
                    report["planner"] = report["planner"].replace(
                        "Qwen3 8B", "GPT-OSS 120B"
                    )
                if name == "groq":
                    delay = provider.meta.get("retry_after", "")
                    next_request = time.monotonic() + max(
                        interval, float(delay) + 1 if delay.isdigit() else 0
                    )
                await agent.verify_report(data, report)
                if history and history[0]["packet"] != provider.meta["packet"]:
                    raise ValueError("Retry input changed")
                row = dict(
                    id=item["id"],
                    arm=arm,
                    provider=name,
                    attempt=1 + len(history),
                    elapsed_ms=elapsed,
                    decision=d["decision"],
                    blocked=d["blocked"],
                    change=change,
                    report=report,
                    **provider.meta,
                )
                with path.open("a", encoding="utf8") as f:
                    f.write(json.dumps(row, separators=(",", ":")) + "\n")
                print(
                    arm,
                    item["index"],
                    name,
                    row["status"],
                    row["raw"],
                    report["goals"],
                    flush=True,
                )
                if row["status"] in {"400", "401", "403", "404", "invalid"}:
                    raise SystemExit("Check provider response before continuing")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=IDENTITY)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument(
        "--providers", nargs="+", choices=["qwen", "groq"], default=["qwen"]
    )
    parser.add_argument("--retry", action="store_true")
    args = parser.parse_args()
    asyncio.run(
        main(
            args.arm,
            args.out / args.arm,
            os.environ.pop("GROQ_API_KEY", None),
            args.providers,
            args.retry,
        )
    )

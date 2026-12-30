# How to reproduce Phase 7

[Read the comparison](PHASE7.md) · [Frozen source at 9062d5d](https://github.com/bouchamaboubkeur-tech/5-TraceLens-MCP/tree/9062d5d26bb18c1ef95bef79105ff2c72a97e126)

## What is measured

Each test is a synthetic Synapse release investigation. The host checks fixture identity, coverage, issue counts and the release policy. It presents a short menu of applicable diagnostics to the model. The returned action can be changed by coverage rules. The agent then requests observations and constructs a report from cited records. Only the diagnostic selection uses an LLM.

The 30 previously unused cases contain five cases per family. Their definitions and keys were committed before testing. They share a generator with development, have no independent human grading and are now spent. Any later tuning needs a fresh test set.

The [frozen grader](bench.py) requires a correct policy decision, all named evidence, the expected recovery behavior, valid claim and timing values and no flagged content or budget violation. The first run of each task is the primary outcome. All six no-inference outcomes count toward the system score. The model-eligible subset excludes the five coverage cases and the comparison-tool outage. All arms received the same cases in the same order. For stability, cases 1 and 4 in each family were selected before scoring and run two additional times per model approach. Two of these twelve cases stop before model selection.

We used the [in-memory replay transport](replay.py) to inject deterministic outcomes at the tool interface. No live MCP subprocess time, UI time or real infrastructure faults enter those results. Misleading notes are stripped before inference. That family tests the complete system with distracting observations and does not establish that either raw model resists malicious prompts.

## Model settings

| Setting | Local | Hosted |
|---|---|---|
| Model | Ollama qwen3:8b | Groq openai/gpt-oss-120b |
| Sampling | Temperature 0, thinking off | Temperature 0, low reasoning effort |
| Output | Schema-constrained action, 48-token cap | Strict JSON schema, 512-token cap including reasoning |
| Inputs | Same system and user messages and ordered action labels | Same, provider-specific wrapping |
| Host limits | Eight tool attempts, 60 seconds, one correction for a malformed choice | Same |

Groq has a larger completion allowance for provider reasoning. The action vocabulary and information available to both systems were identical. [Groq structured output documentation](https://console.groq.com/docs/structured-outputs) describes strict schema support. [Model metadata](phase7_results/qwen/warmup.json) records the local digest and runtime. Token accounting and model templates differ. Output counts are provider-reported and do not measure visible verbosity.

The runner made a separate unscored readiness check per model approach. Timed durations cover the investigation including HTTP, local processing and provider execution, with a new HTTP client per model call. Intentional pacing and initial readiness checks are excluded. The initial local and hosted batches ran concurrently on different inference backends. Timing is descriptive for this setup and cannot isolate hardware, network or model effects.

## Provider availability

The first Groq pass used a 2.1-second minimum interval plus any longer provider retry delay. We retained rejected requests as first-attempt failures. For a second analysis, the [collector](phase7_collect.py) requested only slots without an answer due to HTTP 429. It waits at least 9.5 seconds and checks the prompt and action fingerprint. No incorrect model answer can be replaced. The completed sample uses the first returned answer for each slot. This does not repair first-attempt latency or reliability. The original host labels HTTP failures as “local model” for any adapter. The HTTP status in the Groq records identifies the real source.

## Audit without network access

Use the Python environment described in the [README](../README.md). Run from the repository root in PowerShell.

```powershell
$env:PYTHONPATH = "$PWD/src"
.\.venv\Scripts\python.exe -m evaluation.phase7_summary
.\.venv\Scripts\python.exe -m evaluation.phase7_audit
.\.venv\Scripts\python.exe -m evaluation.phase7_routing
.\.venv\Scripts\python.exe -m pytest -q
```

The [summary](phase7_summary.py) checks schedule order and prompt fingerprints. The [audit](phase7_audit.py) regenerates synthetic tool observations, supplies each stored model choice and compares the resulting decisions, evidence keys, errors and grades. It also checks that cited evidence IDs exist. This is a reproducibility check. Citation resolution alone cannot establish semantic precision.

The [routing analysis](phase7_routing.py) replays each recorded choice with only the keyword-based coverage override bypassed. All other validation, adjacent-turn checks, budgets and scoring are retained. This secondary diagnostic has no effect on primary scores.

## Run fresh measurements

Only the last two provider commands below can contact Groq. They require a process-scoped `GROQ_API_KEY` and may incur charges. Never put a credential in this repository. There is no automatic cloud fallback. Fresh measurements go under ignored `reports/phase7/`. Existing slots there are resumed, so use a clean checkout for a new run.

```powershell
$env:PYTHONPATH = "$PWD/src"
foreach ($arm in 'checklist','rules','single','qwen') {
    .\.venv\Scripts\python.exe -m evaluation.phase7 $arm
}
.\.venv\Scripts\python.exe -m evaluation.phase7 groq
.\.venv\Scripts\python.exe -m evaluation.phase7_collect
.\.venv\Scripts\python.exe -m evaluation.phase7_summary reports/phase7
.\.venv\Scripts\python.exe -m evaluation.phase7_audit reports/phase7
```

The archived files contain only the synthetic scores, action choices, evidence identifiers and timing or usage metadata. They omit API credentials, raw provider responses and private reasoning.

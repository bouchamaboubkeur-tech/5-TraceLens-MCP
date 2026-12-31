# Phase 7.5 · Experiment design

[Results](PHASE75.md) · [Per-question matrix](phase75_results/QUESTIONS.md) · [Frozen cases](fresh.py) · [Planner](../src/tracelens/planner.py)

## What changed

Previously the planner selected one route, then keyword rules could redirect it. A question about two changed claims could never collect both an added and a resolved discrepancy in a single run. The old host could also mistake “do not compare latency” for a request to investigate latency.

The new CLI passes a question and a finite menu of evidence plans to the model. The host builds the menu from observed issue groups. Only the host knows how to convert a choice into arguments for the MCP servers. The planner distinguishes four questions.

| Goal | Evidence |
|---|---|
| New | Candidate observation and reference for the first newly failing turn |
| Fixed | Baseline observation and reference for a failure that disappeared |
| Shared | Candidate observation and reference for an issue listed in both runs |
| Timing | Both runs' slowest visible requests, their inference times and retries |

Any two available goals can be combined. If two newly failed turns are adjacent in the same conversation, a separate plan can inspect both and compare the discrepancies. The host records required and completed steps. It checks the remaining budget before each pair of reads and preserves completed evidence if a later read fails. The verifier still checks claims and computes the recommendation. There is no keyword override on the new route.

The semantic planner is the default in the library and when using the CLI with `--ask`. The library retains the original `candidate` variant for comparison and older experiments. Use `investigate(host, task, qwen, "semantic")` for the new path.

## Pairing and scoring

The [dataset commit](https://github.com/bouchamaboubkeur-tech/5-TraceLens-MCP/commit/f123bf6) fixes the questions, labels, measurements and scoring before either model was tested on them. The [runner commit](https://github.com/bouchamaboubkeur-tech/5-TraceLens-MCP/commit/39da93f) fixes both planners for the trials. The Phase 7 agent logic remains available as the baseline. This change concerns inference and tool selection. Neither model was retrained.

The set has 24 questions across six synthetic inventory reconciliation snapshots. Each prompt requires model inference. Multiple questions use the same observations to make intent matter. There are four questions in each family, covering direction of change, performance, mixed requests, consecutive failures, exclusions and two different claim changes. Stock values replace the earlier budget examples. Two snapshots simulate a transient measurement failure. Nine questions therefore require one retry. The fixtures reuse the existing tool-response interface.

Each provider ran both planners on every question. The order alternates by question so each planner ran first twelve times. Each pair gets the same question and observations. Menus and system instructions differ across planners. Prompt fingerprints are compared across providers within each planner. The published rows contain actions, evidence keys, errors, timing and token counts. The model never receives the expected plan or answer key.

- **Complete** requires all requested diagnostic categories, the correct decision, matching measurement values, the expected adjacent-turn comparison where applicable, no unresolved errors and no more than eight tool attempts. Extra categories are allowed.
- **Exact** adds a requirement that no extra diagnostic category was collected. Both metrics ignore the common release summary that accompanies every investigation.
- **Reachable** means at least one valid model action could achieve the score. The [offline enumeration](phase75_capacity.py) checks every available action, including host overrides. It measures the planner's capability ceiling and does not assign model credit for selecting the right action.
- **Paired gains and regressions** count questions that changed from incomplete to complete or vice versa. The [summary](phase75_results/summary.json) also records each transition for exact scope.

These are deliberately challenging diagnostic requests. A low baseline on this set does not contradict its Phase 7 score. The experiment is small, synthetic and contains correlated questions. It is not a representative sample of production incidents. The same developer authored the scenarios and agent, without an independent review of the gold labels. The evidence checks cannot prove a root cause or rule out every unsupported interpretation. Keep these questions for regression checks and use different cases for any future generalization claim.

## Timing and transport

The timed run used the same deterministic in-memory replay transport for all four conditions. Measured time includes local tool simulation, HTTP, inference and verification. It excludes readiness requests, rate pacing and server startup. It does not measure production throughput. The Groq runner spaces successive calls by at least 9.5 seconds and logs HTTP failures separately. Provider-reported tokens are not directly comparable across tokenizers. The Qwen and Groq adapters keep their Phase 7 sampling and structured-output settings.

The [offline audit](phase75_audit.py) regenerates both plans from saved model choices, checks prompt fingerprints and reproduces all grades and timing evidence. The [stdio cross-check](phase75_stdio.py) runs the recorded actions through separate Runs and Specs MCP processes for each snapshot. Its injected timeouts occur at the client boundary. This verifies tool dispatch and evidence transport without re-querying either model. A separate [local Synapse trace](demo/compound/brief.md) shows the live CLI using the original servers and Qwen.

## Reproduce the analysis without credentials

Run from the repository root in PowerShell after installing the locked dependencies in the [README](../README.md).

```powershell
$env:PYTHONPATH = "$PWD/src"
.\.venv\Scripts\python.exe -m evaluation.phase75_audit
.\.venv\Scripts\python.exe -m evaluation.phase75_capacity
.\.venv\Scripts\python.exe -m evaluation.phase75_stdio
.\.venv\Scripts\python.exe -m pytest -q
```

## Run new measurements

The following commands save results in ignored `reports/phase75/`. Completed slots resume automatically. For a fully independent rerun use a fresh checkout. Start Ollama with `qwen3:8b` available. The Groq command requires a process-scoped `GROQ_API_KEY` and may incur charges. It is the only command here that contacts Groq.

```powershell
$env:PYTHONPATH = "$PWD/src"
.\.venv\Scripts\python.exe -m evaluation.phase75 qwen
.\.venv\Scripts\python.exe -m evaluation.phase75 groq
.\.venv\Scripts\python.exe -m evaluation.phase75_audit --root reports/phase75
```

The two providers are optional for ordinary use. The CLI has no automatic cloud fallback.

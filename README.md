# TraceLens MCP

**Can you trust a perfect graph F1 score?** In a Synapse replay, both graph scores stayed at 1.00 while correct claim states fell from 10/12 to 8/12. TraceLens follows that discrepancy through two independent MCP servers and identifies the turns that changed.

[Phase 7.5 comparison](evaluation/PHASE75.md) · [Compound investigation](evaluation/demo/compound/brief.md) · [Status investigation](evaluation/demo/continuity/brief.md) · [Latency investigation](evaluation/demo/peaks/brief.md) · [Development benchmark](evaluation/RESULTS.md) · [Project roadmap](PROJECT_PLAN.md)

## Try it on Windows

From this repository in PowerShell, with Python 3.12 available as `python`

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\run.cmd v2 v3
.\run.cmd v3 v4
.\run.cmd v2
```

These three offline comparisons yield **hold**, **pass** and **insufficient evidence**. Both servers start automatically. No Synapse checkout or API key is needed. Use `--mode burst` or `--mode isolated` for the other suites.

For local inference, start Ollama and run

```powershell
ollama pull qwen3:8b
.\run.cmd v2 v3 --ask "Show the new failure alongside the one that also existed before."
.\run.cmd v2 v3 --ask "Which run had the larger visible latency at its slowest turn? Compare inference times too."
```

Each run writes a Markdown brief, typed JSON decision and ordered JSONL evidence trace under `reports/`. Inspect a saved run without model access

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/replay.py evaluation/demo/continuity
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check src tests scripts
```

## How the investigation works

```mermaid
flowchart LR
   CLI --> H[Python host]
   H <-->|local structured choices| Q[Qwen3 8B]
   H <-->|MCP stdio| R[Runs]
   H <-->|MCP stdio| S[Specs]
   R --> A[Measurements]
   S --> B[Expected claims]
   H --> C[Decision and evidence trace]
```

1. The host opens two MCP sessions, discovers seven tools, checks schemas and reads the metrics resource. Three initial calls identify runs, compare metrics and locate issue changes.
2. A fixed policy holds on new failures or incomplete candidate coverage. Missing versions or incompatible fixtures lead to insufficient evidence. Passing applies only to the selected comparison.
3. Without a question, a checklist compares up to two new claim failures. With a question, Qwen selects one or two evidence goals from the available observations. It can compare a new discrepancy with a repaired or shared one, pair either with performance measurements, or inspect successive turns. A status action fetches both observed and expected claims. A timing action locates the slowest visible turn. The host caps the investigation at eight tool attempts including retries. The default agent allows one correction for a malformed model choice.
4. Python computes the claim differences and cites the supporting records. The verifier reconstructs each supported finding from the trace. Qwen chooses diagnostics and cannot change the release policy.

## Inspect the protocol

With Node.js and the MCP Inspector CLI, run these from the repository root

```powershell
npx -y @modelcontextprotocol/inspector --cli .venv/Scripts/python.exe src/tracelens/runs.py --method tools/list
npx -y @modelcontextprotocol/inspector --cli .venv/Scripts/python.exe src/tracelens/specs.py --method resources/list
```

[Runs](src/tracelens/runs.py) exposes list_runs, compare_runs, list_changes, inspect_turn and slowest_turn. [Specs](src/tracelens/specs.py) exposes expected_state, find_cases and `spec://metrics/replay`. [The integration tests](tests/test_tracelens.py) also swap in a standalone clean comparison server and confirm that an unapproved tool stays hidden.

## Evidence and limits

The included synthetic snapshots come from Synapse Phase 10 reports v2–v4. [The importer](scripts/import_synapse.py) checks their fixture digest and selects measurement fields. Expected states follow the original scorer's budget replacement and suggestion rules. The source reports lack a scorer revision. The four familiar conversations do not measure generalization.

## Phase 7.5 · Evidence planning

On 24 fresh synthetic questions, Qwen3 8B improved from **11 to 22** complete investigations and GPT-OSS 120B improved from **13 to 23** with all answers collected. The previous host could express a complete answer to only 16 of those questions. The new planner can express all 24.

[Read the comparison](evaluation/PHASE75.md) · [Inspect all 96 actions](evaluation/phase75_results/QUESTIONS.md) · [Reproduce the audit](evaluation/PHASE75_METHOD.md)

## Phase 7 · Reserved evaluation

[Read the full Qwen3 8B vs GPT-OSS 120B comparison](evaluation/PHASE7.md) · [Reproduce the measurements](evaluation/PHASE7_METHOD.md)

On 30 reserved synthetic investigations, the local agent passed **25/30**. The hosted agent passed **18/30** on its first attempts and **24/30** after collecting the seven rate-limited answers. Both systems made all 30 release decisions correctly. The gap was in collecting the requested evidence and handling unavailable tools.

## Development evaluation

The local Qwen agent and a rules-only control both passed 30/30 development cases. On a separate set of twelve questions about the same evidence, the agent answered 10 correctly and the control answered 5. The [evaluation report](evaluation/RESULTS.md) includes the two misses, raw results, latency comparisons and reproduction commands.

Phases 0–7.5 are implemented. The original Phase 3 demos remain available under evaluation/demo/status and evaluation/demo/latency for comparison. The current agent checks adjacent failures, compares timing across runs and reports partial evidence when a lookup fails. It supports the bundled Synapse schema. Both servers run under one OS account. The Groq adapter is isolated in evaluation code. Normal CLI investigations stay local.

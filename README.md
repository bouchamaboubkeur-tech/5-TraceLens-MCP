# TraceLens MCP

**Can you trust a perfect graph F1 score?** In a Synapse replay, both graph scores stayed at 1.00 while correct claim states fell from 10/12 to 8/12. TraceLens follows that discrepancy through two independent MCP servers and identifies the turns that changed.

[Status investigation](evaluation/demo/status/brief.md) · [Latency investigation](evaluation/demo/latency/brief.md) · [Project roadmap](PROJECT_PLAN.md)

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
.\run.cmd v2 v3 --ask "Investigate the status regression. Compare the first newly failing turn with the expected claims."
.\run.cmd v2 v3 --ask "Which run had the larger visible latency at its slowest turn? Compare inference times too."
```

Each run writes a Markdown brief, typed JSON decision and ordered JSONL evidence trace under `reports/`. Inspect a saved run without model access

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/replay.py evaluation/demo/status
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
3. Without a question, a checklist compares up to two new claim failures. With a question, Qwen selects schema-constrained actions from the observed changes and can stop early. A status action fetches both observed and expected claims. A timing action locates the slowest visible turn. The host caps the investigation at eight successful tool calls and six model steps.
4. Python computes the claim differences and cites the supporting records. Qwen's interpretation is displayed separately and cannot change the decision.

## Inspect the protocol

With Node.js and the MCP Inspector CLI, run these from the repository root

```powershell
npx -y @modelcontextprotocol/inspector --cli .venv/Scripts/python.exe src/tracelens/runs.py --method tools/list
npx -y @modelcontextprotocol/inspector --cli .venv/Scripts/python.exe src/tracelens/specs.py --method resources/list
```

[Runs](src/tracelens/runs.py) exposes list_runs, compare_runs, list_changes, inspect_turn and slowest_turn. [Specs](src/tracelens/specs.py) exposes expected_state, find_cases and `spec://metrics/replay`. [The integration tests](tests/test_tracelens.py) also swap in a standalone clean comparison server and confirm that an unapproved tool stays hidden.

## Evidence and limits

The included synthetic snapshots come from Synapse Phase 10 reports v2–v4. [The importer](scripts/import_synapse.py) checks their fixture digest and selects measurement fields. Expected states follow the original scorer's budget replacement and suggestion rules. The source reports lack a scorer revision. The four familiar conversations do not measure generalization.

During development, unrestricted native tool arguments led Qwen to inspect an unrelated turn. Constraining the action space and pairing both lookups fixed that example. The saved status run correctly identifies a €350 claim category mismatch at Nova 5, but its final sentence overgeneralizes beyond that turn. Use the cited findings for decisions. Model prose remains unverified until Phase 4.

This is the Phase 0–3 prototype. Only the bundled Synapse schema is supported. Server separation is logical, with both processes running under the same OS account. Recovery, blind evaluation, optimization and the optional Groq comparison remain future work. No frontend or remote inference is required.

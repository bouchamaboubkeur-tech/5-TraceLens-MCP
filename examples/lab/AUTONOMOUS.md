# Autonomous evaluation and MCP investigation

TraceLens tests two versions of an application against a shared set of requirements. The release brief answers three questions. What changed? Which observations support that conclusion? Is the evidence sufficient to release this candidate under the configured policy?

Use the [setup instructions](../../README.md#run-it-live) and run commands from the repository root. Start Ollama with `qwen3:8b` installed for the model-assisted examples. On other platforms use `PYTHONPATH=src python -m tracelens.lab` in the project virtual environment in place of `.\evaluate.cmd`.

## One command with Qwen

```powershell
.\evaluate.cmd evaluate examples/lab/ollama.json --follow-up
```

This example uses two different system prompts on the same local Qwen model. The candidate deliberately changes a support routing instruction. Both prompts receive the same test messages. The project configuration supplies the trusted routing labels. To connect another application, follow the [target mapping guide](README.md#connect-your-application).

1. **Generate and freeze.** By default, request two Qwen variations in addition to the configured cases and boundary checks. Use `--generate N` to change this or `--suite examples/lab/recording/suite.json` to reuse the original four questions. `--dry-run` plans and estimates the primary run without calling the applications. Planning can call local Ollama. Reuse a saved suite for identical inputs.
2. **Execute and grade.** Alternate target order between cases. Each version has independent sessions and history. Deterministic checks score matching turns. Optional `--judge` records advisory rubric votes. Those votes cannot authorize release.
3. **Investigate.** The host discovers five read-only MCP tools. The planner selects evidence goals from observed outcomes and the question. Use `--question "Which new failures appeared on consecutive turns?"` to steer this investigation.
4. **Decide and report.** Python verifies the matched observations and applies the policy independently of the model. Optional retesting uses remaining application budget. Read `brief.md` in the printed run folder.

## No-model shopping demo

Start the deterministic test applications in one terminal.

```powershell
.\evaluate.cmd serve
```

In a second terminal, run the workflow with the local fallback planner.

```powershell
.\evaluate.cmd evaluate examples/lab/shopping.json --rules-only --follow-up
```

Expect **HOLD**. Five of six paired checks regress. The candidate recommends a $650 laptop against an explicit $500 limit, then a $700 laptop on a follow-up that inherits the same limit. The earlier failure rules out forgetting the prior turn as the sole explanation. The optional reminder test repeats the first two turns on both versions, adding four requests to the twelve primary requests.

## Ask about a saved run

Set `$run` to the folder printed by the command. The target applications may now be stopped.

```powershell
$run = 'reports/REPLACE_WITH_RUN_ID'
.\evaluate.cmd ask $run "Which new failure has a passing counterexample?"
.\evaluate.cmd ask $run "Did the same regression repeat on adjacent turns?"
.\evaluate.cmd ask $run "Which matched request had the largest latency increase?"
.\evaluate.cmd ask $run "Which requirements have missing coverage?" --rules-only
.\evaluate.cmd replay $run
```

Each question is independent and scoped to the supplied recording. `ask` can contact local Ollama for planning. Add `--rules-only` to use the deterministic planner and real MCP sessions without Ollama. Question traces go to `reports/questions/`. For a Phase 12 recording, supply its project explicitly.

```powershell
.\evaluate.cmd ask examples/lab/recording "Compare the regression with its passing seed" --config examples/lab/ollama.json --rules-only
```

The recorded seed routed the charge to billing. A generated variation routed to access on the candidate. A later live run failed both wordings, even though its median request time improved. These synthetic runs show why an investigator should distinguish an observed difference from a proven cause.

### How the agent selects evidence

| Question | MCP evidence |
|---|---|
| New, persistent or repaired failure | Runs compares paired outcomes. For new failures it lists regressions. Specs resolves the rule and case. Runs returns scoped observations. |
| Consecutive turns | Match the same conversation, rule and repetition. Prefer a neighboring regression over a passing turn. |
| Counterexample | Look for a stable pass under the same rule and repetition. Prefer the original seed at the same turn. Report when no match exists. |
| Latency | Compare successful matched requests and identify the largest candidate-minus-baseline delta. A negative maximum means every measured pair in scope got faster. |
| Coverage | Compare planned and scored checks for every requirement, including rules with no scheduled examples. |

Runs exposes `compare_cases`, `list_regressions` and `get_observation`. Specs exposes `get_requirement` and `get_case`. Each server receives a filtered snapshot of one run. Raw application prose stays outside the planner context. The host checks returned values against local evidence, caches repeated lookups and allows at most eight MCP tool attempts per question. If a tool is unavailable, findings requiring that tool are withheld. A planner failure falls back to local rules. Neither server can execute application tests.

## Release policy

The optional top-level `policy` object accepts these fields. This example requires at least 95% of comparable checks to pass and limits the candidate median to 2,000 ms.

```json
{
  "policy": {
    "max_new_failures": 0,
    "min_pass_rate": 0.95,
    "max_median_ms": 2000
  }
}
```

- Incompatible runs or altered evidence fail validation. Replay reports insufficient evidence and exits with an error.
- **HOLD** when a comparable critical check fails or a configured threshold is breached. A verified blocker takes precedence over missing checks elsewhere.
- **INSUFFICIENT EVIDENCE** when trusted checks, mandatory grades or coverage are missing and no blocker is verified. Exploratory rules are optional. Rubric-only evaluations cannot pass automatically.
- **PASS** when mandatory coverage and the configured gates are satisfied. Defaults allow zero new failures, set the minimum pass rate to zero and leave latency uncapped. A persistent noncritical failure can therefore coexist with PASS. Set stricter thresholds for absolute quality requirements.

A pair is a case, repetition, turn and rule. Latency counts each matched request once, even when it supports several rules. `P1` identifies the first change in `scores.json`. `E1` identifies the first successful tool record in the corresponding investigation. The decision is a recommendation. TraceLens never deploys the application.

## Follow-up and interruption handling

`--follow-up` permits at most one additional round on both targets. The host first looks for a regression on an inherited catalog limit. If present, it repeats the conversation prefix with the limit explicitly restated. Otherwise it looks for a passing seed and failing variation, then repeats both to check consistency. It skips retesting if no supported question applies or the remaining call and estimated-cost budgets cannot cover the round. The extra observations live under `followup/` and never change the original score.

Use Ctrl+C to cancel. Once execution has a checkpoint, resume with the original project and folder. If a limit stopped the run, increase only `max_calls` or `max_cost` before resuming.

```powershell
.\evaluate.cmd resume examples/lab/shopping.json $run
```

The runner reserves each attempt before dispatch. It restores conversation IDs and responses, skips completed requests and leaves ambiguous attempts marked `unconfirmed`. Dependent turns on that target remain unavailable. A fresh run is necessary to retry an ambiguous operation. Use one process per run folder. Planning before the first checkpoint cannot be resumed.

## Local artifacts and verification

`project.json`, `options.json`, `suite.json`, `checkpoint.json` and `manifest.json` capture the configuration and execution. `scores.json`, `investigation.json`, `decision.json` and `brief.md` explain the result. Keep the directory private. It can contain system prompts, endpoint addresses and application replies. Use environment-variable names for authentication and test accounts with harmless operations.

`replay` checks the saved file index, recomputes deterministic grades and the decision, and reconstructs findings from recorded tool calls. No application, MCP process or model is required. File digests detect accidental changes and do not authenticate the author. Only open trusted run folders.

[Implementation](../../src/tracelens/lab/workflow.py) · [MCP tools](../../src/tracelens/lab/server.py) · [Investigation planner](../../src/tracelens/lab/investigate.py) · [Policy](../../src/tracelens/lab/release.py) · [Tests](../../tests/test_autonomous.py)

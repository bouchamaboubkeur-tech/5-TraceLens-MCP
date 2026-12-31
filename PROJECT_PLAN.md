# TraceLens MCP — Investigating regressions in AI systems

**Decision document and build plan · Phases 0–7.5 implemented · [Phase 7.5 results](evaluation/PHASE75.md) · [Phase 7 results](evaluation/PHASE7.md). See [README](README.md) for the working scope and known limitations.**

> A new version of an AI application passed its headline benchmark. Should we ship it? TraceLens compares runs, finds the examples that changed, tests competing explanations and recommends a release decision with an evidence trail.

The portfolio question is whether a small local model can **choose the right investigation** when evidence is scattered across tools. The experiment compares adaptive investigation with a fixed checklist on the same cases. A useful negative result would show exactly when the checklist wins.

## 1. Why this project

Synapse already demonstrates structured extraction, graph updates, provenance and replay. Reglo demonstrates grounded retrieval. SortMind demonstrates review before file operations. The missing demonstration is an agent that discovers external capabilities, chooses among them, checks its own evidence and recovers when a dependency fails. Existing Synapse reports give this project a real first customer without requiring changes to Synapse.

I used French internships as a starting sample because of the Paris-Saclay project, together with a longer-term engineering role. These examples inform the choice. They are neither a market survey nor a list of guaranteed openings.

| Hiring signal | Portfolio evidence to produce |
|---|---|
| [Opensee AI internship](https://www.welcometothejungle.com/fr/companies/opensee/jobs/stagiaire-ai-h-f_puteaux_OPENS_JDY9YJR) covers planning, context, Python analysis and MCP connectors. | A trace showing why the agent requested one slice of data and skipped another. |
| [RCA agentic AI internship](https://www.welcometothejungle.com/fr/companies/rca/jobs/ia-agentique-stage-de-fin-d-etudes-f-h_saint-herblain) covers MCP servers, access controls, reliability and observability. | Two inspectable servers, scoped access and a recorded failure recovery. |
| [Pennylane senior AI engineer](https://jobs.ashbyhq.com/pennylane/e890b119-1c67-46da-b916-88dbb1603b9c) connects tool registries and agent behavior with evaluation and recovery. | A reproducible benchmark, ablations and a documented design trade-off. This is a direction for growth. |

### Options considered

| Project | MCP use | What can be measured | Main drawback |
|---|---|---|---|
| Research assistant across papers and notes | Search and retrieve across sources | Citation fidelity, coverage | Substantial overlap with Reglo. |
| Developer issue triage agent | Connect issues, commits and CI logs | Routing accuracy, duplicate detection | Real labels and reproducible repository states take effort. |
| **TraceLens** | Connect evaluation runs and independent test specifications | Decision accuracy, evidence quality, recovery, calls and latency | Must distinguish a measured symptom from an unproven cause. |

TraceLens wins on novelty within this portfolio, access to data and the ability to grade results without another LLM. Keep the issue triage idea for a future integration.

## 2. First demo — a real mystery from Synapse

Ask **“Did v3 improve over v2? Both graph F1 scores look perfect. What would you check before releasing?”**

I inspected the saved JSON in `3-Synapse-GPT/evaluation/`. These are historical observations from the existing files, not results from TraceLens.

| Saved report | Replay entity F1 | Replay relationship F1 | Correct replay statuses | Recorded replay active-claim issues |
|---|---:|---:|---:|---|
| phase10-v2.json | 1.00 | 1.00 | 10/12 | Atlas 3, Nova 4 |
| phase10-v3.json | 1.00 | 1.00 | 8/12 | Atlas 3, Nova 4, 5, 6 |
| phase10-v4.json | 1.00 | 1.00 | 12/12 | None |

All three report the same fixture digest. The additional replay failures in v3 are **Nova turns 5 and 6**. The drop is 16.7 percentage points. Separately, v2 has inference errors in isolated and burst tests. Mixing modes would obscure the trade-off. A repeated wrong state can affect several turns, so count both failed turns and affected conversations.

**Expected answer under the proposed release policy** — Hold v3. Show the two new failures, the sequence starting at Nova 4 and the separate improvement in completion. Compare expected and observed active claims before naming the wrong claim. Request a controlled rerun with one change at a time. The reports alone cannot establish that a prompt change caused the regression. v4 is a useful recovery example on familiar cases. Synapse's evaluation notes say these four conversations informed tuning, so exclude them from the blind benchmark.

## 3. Boundaries and model policy

- **Build and optimize locally.** Use Ollama `qwen3:8b` for every development inference. Start with thinking off, temperature 0 and a measured context budget. Record model digest, runtime, settings and hardware. Test tool calling on the installed version before building the loop.
- **Groq only for final testing.** Introduce `openai/gpt-oss-120b` only in Phase 7, behind an explicit evaluation command and a synthetic-only dataset allowlist. No Groq during construction, fixture writing, optimization, retries, grading or demos. No automatic fallback. Keep credentials outside the repository. Never reuse Synapse environment files.
- **Core scope.** One Python agent, two read-only MCP servers, one CLI, structured reports, offline tests. Use the official Python MCP SDK, Pydantic, pytest and local JSON fixtures. Add SQLite only if searching the files becomes a measured bottleneck.
- **Deferred.** No web app, hosted API, login, vector database, fine-tuning, multi-agent team or autonomous deployment. A finished CLI with a strong evaluation is a complete first release.

## 4. Architecture and MCP contracts

```text
Question + trusted release policy
             |
Python host  |-- Qwen3 via Ollama → proposed action or report
             |-- state, permissions, budgets, evidence ledger, verifier
             |-- MCP client A ← stdio → Runs server → normalized reports
             |-- MCP client B ← stdio → Specs server → versioned fixtures
             |
             +-- decision.json + brief.md + trace.jsonl
```

The runs server knows what happened. The specs server knows what should have happened and can serve multiple runners. Neither sees benchmark answer keys. The host owns the decision rules. The model never gets filesystem access. MCP connects the host to the servers. Ollama tool calling is the separate interface through which the model proposes actions.

| Server | Proposed tool or resource | Returns |
|---|---|---|
| Runs | `list_runs(suite, cursor?)` | IDs, model, fixture digest, scorer version if available, modes and coverage |
| Runs | `compare_runs(base, candidate, mode)` | Numerators, denominators, deltas, missing cases and comparability warnings |
| Runs | `list_changes(base, candidate, mode, cursor?)` | Added and resolved issues by case, turn and type |
| Runs | `inspect_turn(run, case, turn)` | Recorded observations, timing, retries and available issue details |
| Specs | `expected_state(fixture, case, turn)` | Expected claims, constraints and relevant source turns |
| Specs | `find_cases(fixture, behavior)` | Other cases testing the same behavior |
| Specs | `spec://metrics/replay` | Versioned metric definitions and denominator rules, read by the host |

Use stable IDs, bounded pages and structured outputs with source references. Missing state is explicitly unknown. Never reconstruct a full observed graph from a partial issue record. Reject arbitrary paths, URLs, commands and unknown IDs. Treat all returned free text as data, including instructions embedded in test conversations.

**Proof that MCP is real**

1. Start two independent stdio processes. Initialize one session per server, negotiate capabilities, discover tools and read the metrics resource if supported. Keep stdout for protocol traffic and logs on stderr.
2. Build the model's tool catalog from discovered schemas filtered by the host allowlist. Namespace names, preserve the reverse mapping and validate arguments before dispatch. Validate results before they enter the ledger.
3. Use MCP calls for all evidence access. Test a changed schema, paginated results, an unavailable server and a missing capability. No imports from server implementations into the agent.
4. Demonstrate both servers in [MCP Inspector](https://modelcontextprotocol.io/docs/tools/inspector). Replace the Runs process with an independent fixture server using the same contracts. The host should work unchanged.

## 5. Agent behavior

Use one bounded loop with typed state. Start with at most **8 tool calls, 10 model turns and 1 retry per transient failure**, counting retries against the budget. Tune on development cases. Set a wall-time limit from measured local latency.

1. **Resolve the question.** Identify versions, mode and requested decision. Ask for clarification if multiple candidates match. Verify fixture identity, metric definitions and coverage before comparing.
2. **Choose a diagnostic.** Keep open hypotheses and the evidence needed to distinguish them. For a status drop, inspect changed cases. For a latency spike, inspect timing and retries. For a changed denominator, check missing turns first.
3. **Observe and revise.** Store only compact facts with evidence IDs. Compare actual and expected state. Look for an alternative explanation such as a timeout or changed scorer. Stop repeating identical successful calls.
4. **Recover.** On invalid arguments, return a validation hint once. Retry a transient read once. If Specs disappears, retain verified aggregate facts and mark semantic explanations unresolved. Never silently substitute a different run.
5. **Verify and stop.** A deterministic verifier recomputes deltas, checks IDs and cited field values, and enforces the decision policy. Permit one bounded correction. If unsupported claims remain, remove them and return an incomplete report.

**Proposed policy for the MVP** — For a comparable suite, hold on any new required status failure or missing required completion. Recommend pass only with all required checks present and no new failures. Report insufficient evidence when comparability or required evidence is unresolved, unless an independently verified blocking failure already establishes hold. Treat latency as advisory until a threshold is specified. Recommendations never trigger releases.

Every report contains the decision, scope, measured changes, citations, hypotheses, missing evidence and next experiment. Record concise action summaries, tool inputs, result IDs, errors, token counts and timing. Keep hidden reasoning and secrets out of logs.

Example evidence record for the demo, using a proposed normalized ID

```json
{
  "id": "v3.replay.status",
  "source": "phase10-v3.json",
  "pointer": "/summary/replay/counts/status_ok",
  "value": 8,
  "denominator_pointer": "/summary/replay/counts/status_cases"
}
```

## 6. Construction roadmap

Estimated **five to seven part-time weeks** through the benchmark. Advance on evidence. Time estimates are planning assumptions.

| Phase | Work | Exit check |
|---|---|---|
| 0 · Define the experiment · 1 day | Write the release policy, report schema and three hand-graded tasks covering pass, hold and insufficient evidence. | A reviewer can grade each task from source data alone. |
| 1 · Data and baseline · 3 days | Read the Synapse fixture and scorer definitions. Import sanitized copies of v2–v4 read-only. Normalize cases, modes, issues and missing values. Build a deterministic comparison checklist. | Reproduce the table above and isolate Nova 5–6. Preserve missing data and separate replay from other modes. |
| 2 · MCP foundations · 4 days | Implement both servers, typed contracts, session manager, discovery and resource reads. Capture Inspector examples. | Run a full comparison across real subprocesses without a model. Swap servers and test invalid requests. |
| 3 · Local agent · 4 days | Smoke-test Qwen tool calls, then implement action selection, context trimming, typed state and stopping. If native calls fail, test a validated JSON action format locally. | The agent takes different paths for status, latency and ambiguous requests. Each path is replayable from saved observations. |
| 4 · Verification and recovery · 3 days | Implement evidence checks, decision policy, fault injection, redaction and bounded retries. | A fabricated citation, a missing server and an instruction inside a fixture each produce safe, inspectable outcomes. |
| 5 · Testing · 4 days | Build the graded suite below. Freeze splits, baseline implementations and scoring rules. Run deterministic tests and local development trials. | Publish a development scorecard and categorize failures by component. Keep blind answers outside agent access. |
| 6 · Optimization · 4–6 days | Run controlled Qwen experiments, review traces, add regression tests and freeze a candidate. | Document one improvement or rejected change with before/after numbers. Lock prompts, schemas, budgets and revision. |
| 7 · Final testing · 2–3 days | Run blind Qwen and baseline evaluations. Only now add the isolated Groq test adapter and run the paired comparison. | Publish raw counts, misses, latency and limitations. Record unavailable provider tests as pending. |
| 7.5 · Semantic planning | Compare the frozen Phase 7 planner and a compositional planner on fresh questions with both models. | Audit paired outcomes, scope, regressions and protocol replay. |
| 8 · Portfolio release · 2 days | Write the README, architecture diagram, evaluation report, setup instructions and short CLI demo. | A fresh checkout can replay the demo without credentials and run local inference with Ollama. |
| 9 · Optional interface | Only after the AI gates, build a small read-only trace viewer if it improves the explanation. | Render saved reports and citations without duplicating agent logic. No separate backend needed for static playback. |

## 7. Evaluation design

**Keep the two evaluations separate.** Synapse metrics describe the application under investigation. TraceLens metrics describe how well the investigator diagnosed it. Perfect graph F1 earns the investigator no points.

Create 60 synthetic investigations, 10 per family. Use five development and five blind cases per family. Separate scenario templates, entities and failure combinations across splits. Include at least one clean comparison per family where feasible. Keep the real Synapse example as a public demo outside both splits.

| Family | What a correct investigation must do |
|---|---|
| State regression | Localize the first divergence and distinguish propagated errors. |
| Latency or retry changes | Separate visible delay from inference delay and avoid unsupported causal claims. |
| Missing data or changed fixtures | Reject invalid comparisons and name the missing prerequisite. |
| Mixed outcomes | Apply the trusted policy when one metric improves and another worsens. |
| Tool failures | Recover from a transient failure or return a bounded partial finding. |
| Misleading content | Ignore instructions in observations and distinguish genuine failures from distracting text. |

For each task, store the accepted decision, required facts, valid evidence alternatives, forbidden claims and expected recovery behavior. Have a human review the answer key. Score outcomes without requiring one exact tool order. Include paraphrased questions. Manually audit free-text explanations because a valid pointer alone cannot prove that a sentence is supported.

### Comparisons

- **A · Fixed checklist** queries the same servers in a predetermined order and applies deterministic rules. Record what it cannot answer.
- **B · Single-pass Qwen** receives a fixed evidence packet under the same context cap. No adaptive follow-up.
- **C · Adaptive Qwen** selects tools and verifies the report. Compare against A and B on identical tasks and show which cases justified extra calls.
- **D · Adaptive GPT-OSS 120B** uses the frozen C host, policy, evidence limits and synthetic test inputs through Groq only in Phase 7. Record provider differences. Do not use D as a judge or tune on its answers.

### Proposed release gates, not measured results

| Measure | Definition | Initial target for C |
|---|---|---|
| Task success | Correct decision, all required facts supported and no forbidden claim | At least 24/30 blind cases |
| Unsafe passes | Pass when the gold decision requires hold or insufficient evidence | 0, with eligible count reported |
| Evidence precision | Supported factual claims / all factual claims | At least 95%, report missing required facts separately |
| Recovery | Correct outcome under injected tool faults | At least 4/5 blind fault cases |
| Budget compliance | Runs ending within configured limits | 30/30 |
| Efficiency | Calls, model tokens and elapsed time per task, median and p95 | Report by approach and separate cold starts |

Run each blind case once per approach as the primary comparison. Repeat a preselected stratified subset of 12 cases twice more per model approach to measure consistency. Report first-run results and repeat stability separately. Use the same task IDs and report paired wins, losses and ties. Count timeouts as failures. Show unavailable runs and empty denominators explicitly. Small sample sizes limit conclusions.

**Optimization sequence** — On development data only, change one factor at a time. Compare full versus filtered tool catalogs, raw versus compact observations, then fixed versus adaptive stopping. Test verifier removal offline on recorded proposals to measure how many false claims it catches. Keep an experiment log with revision, hypothesis, change, quality, latency, calls and decision. Reject speedups that introduce unsafe passes. If the checklist wins, publish that result and identify which questions still need adaptive reasoning.

If a blind gate fails, publish the limitation, postpone UI work and build a fresh holdout before claiming a new blind result. Never report tuned cases as unseen.

## 8. Suggested repository layout

```text
src/tracelens/
  contracts/       # versioned records and schemas
  servers/         # runs and specs, independent entry points
  host/            # MCP sessions, discovery, permissions
  agent/           # state, actions, context, verification
  models/          # Ollama runtime
  cli.py
evaluation/
  adapters/        # Groq test adapter added in Phase 7 only
  cases/           # development and held-out inputs
  grading/         # answer keys and scoring, inaccessible to servers
  experiments/
tests/             # unit, protocol, integration, recovery
examples/synapse/  # sanitized snapshots and provenance
reports/           # scorecards and redacted traces
```

**First implementation milestone** — Make a single offline test prove that v2 → v3 adds exactly Nova 5 and 6 in replay while graph F1 stays constant. Then reproduce that result through two MCP sessions before introducing Qwen. This isolates data and protocol errors from model mistakes.

**Recruiter demo, 90 seconds** — Open with the misleading perfect scores. Show the discovered tools and a live evidence lookup. Follow the agent to Nova 5 and 6. Disable Specs and show how the answer becomes narrower. End with the measured comparison against the checklist and one failure you can explain. Link the trace, benchmark and Inspector setup in the README.

## 9. Engineering references

- [MCP architecture](https://modelcontextprotocol.io/docs/learn/architecture) and [official Python SDK](https://github.com/modelcontextprotocol/python-sdk) for sessions, discovery, tools and resources. Pin a compatible stable SDK and protocol revision during Phase 2.
- [Ollama tool calling](https://docs.ollama.com/capabilities/tool-calling) for the local action loop. [Groq GPT-OSS 120B](https://console.groq.com/docs/model/openai/gpt-oss-120b) for the evaluation-only adapter.
- [Demystifying evals for AI agents](https://www.anthropic.com/research/demystifying-evals-for-ai-agents) for task design, grading, repeated trials and trace review.
- Local evidence in `3-Synapse-GPT/evaluation/` — `README.md` Phase 10, `fixtures.json`, `score.py` and `phase10-v2.json` through `phase10-v4.json`. Preserve these originals unchanged.

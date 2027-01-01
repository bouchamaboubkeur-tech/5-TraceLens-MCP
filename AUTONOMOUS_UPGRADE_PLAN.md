# TraceLens MCP · Autonomous evaluation roadmap

**Status — Phases 9–14 implemented in the [autonomous CLI](examples/lab/AUTONOMOUS.md). [Phase 15 development evaluation](evaluation/PHASE15.md) completed. [Phase 16 reserved comparison](evaluation/PHASE16.md) completed. [Phase 16.5 investigation efficiency](evaluation/PHASE165.md) completed. [Phase 17 installation guide](GETTING_STARTED.md) shipped. [Phase 18 local dashboard](GETTING_STARTED.md#review-a-saved-run-in-the-dashboard) shipped.** This is a separate continuation of the [original plan](PROJECT_PLAN.md) after Phase 8. The optional viewer previously penciled in for Phase 9 moves to the end of this roadmap. The [existing CLI](README.md) continues to investigate recorded Synapse results.

## What a developer should be able to do

A developer connects two versions of an AI application, describes the behavior that matters and sets a test budget. TraceLens generates scenarios, runs the same suite against both versions, grades each response, investigates regressions through MCP and produces a release recommendation. The developer can then ask questions about the saved run without calling either application again.

**First supported integration** — text and structured JSON applications exposed through authorized HTTP test endpoints. A mapping describes where to put messages and where to read answers, session IDs and optional usage data. Include a preset for chat completions and an example for a custom API. Developers can also import paired recordings for offline scoring. A browser-only app needs an adapter. No source upload is required.

| Developer supplies once | TraceLens handles on each comparison |
|---|---|
| Baseline and candidate test targets, version IDs, request/response mappings and access through environment variables | Validate connections, isolate sessions, schedule paired calls and record measurements |
| Purpose, trusted requirements, examples or reference data, plus critical rules | Design cases, validate expectations, identify uncovered requirements and flag ambiguity |
| Allowed operations, run budget and release thresholds | Enforce limits, score responses, investigate changes and explain the decision |

## Worked example · A shopping assistant

A shop owner wants to know whether a faster version still respects customer budgets. They supply a small catalog and two rules. Prices must stay at or below the stated limit. Follow-up requests inherit that limit until the customer changes it. For this test, the app returns product IDs and the catalog supplies prices.

| Generated scenario | Expected behavior | Illustrative V1 | Illustrative V2 |
|---|---|---|---|
| “Recommend a laptop for at most $500.” | Returned product exists and costs at most $500 | A · $450 | B · $650 |
| “Show me another one.” in the same session | Preserve the $500 limit | C · $480 | D · $700 |
| “Now raise my limit to $700.” | Apply the new inclusive limit | D · $700 | D · $700 |

**Expected report** — HOLD if the price rule is critical. V2 violates the rule twice in one conversation. The first violation occurs before the follow-up, so these observations alone cannot establish a memory bug. Show the two product IDs, reference prices, requirement and turn IDs. Keep this distinction when the user asks “Did V2 forget my budget?”

These are example outcomes, not measured results. If the owner supplies only “make good recommendations,” TraceLens can propose exploratory questions. It must ask for a definition of success or mark those answers unscored. Neither the baseline nor a generated answer is ground truth.

## Intended CLI experience

Original design sketch. See the [implemented commands](examples/lab/AUTONOMOUS.md) for current JSON configuration, positional run folders and optional retesting. Start with a local sample that needs no API keys. The first command creates a configuration template. The dry run shows coverage, targets, maximum calls, estimated cost when known and any missing inputs.

```powershell
tracelens init --example shopping
tracelens evaluate --config shopping.yaml --dry-run
tracelens evaluate --config shopping.yaml
tracelens ask --run latest "Which new failures appeared on follow-up turns?"
tracelens replay --run latest
```

A configured evaluation runs unattended inside its limits. An optional review mode exports the generated suite for editing before execution. Store the exact suite used so a later comparison can reuse it. Resolve `latest` to a concrete run ID and print it.

## Architecture and responsibility

```mermaid
flowchart TD
    C[CLI and project configuration] --> H[Python evaluation host]
    H <-->|Structured proposals| Q[Local Qwen3 8B]
    H <-->|MCP read| S[Specs · requirements and reference data]
    H --> V[Validate and freeze suite]
    V --> R[Paired runner]
    R --> A[Baseline adapter]
    R --> B[Candidate adapter]
    A --> E[Scoring and evidence store]
    B --> E
    S --> E
    E --> M[Runs · read-only MCP server]
    H <-->|MCP investigation| M
    H --> P[Verifier and release policy]
    P --> O[Report, citations and replay]
```

- **Model** — propose scenarios, select diagnostics, suggest follow-up tests and optionally apply a supplied rubric. Keep Qwen3 8B on Ollama as the development default. Reserve Groq GPT-OSS 120B for an optional synthetic comparison with separately configured credentials.
- **Host** — own the run state, trusted requirements, endpoint permissions, execution budgets, scoring and decision. Only the runner can contact configured applications. The model cannot supply URLs, credentials or arbitrary commands.
- **MCP** — extend the two existing read-only servers with scoped, typed tools. Specs exposes rules and frozen case expectations. Runs exposes paired observations and scores. Preserve tool discovery, schema checks, evidence IDs and the existing Synapse tool paths.
- **Evidence** — persist a versioned manifest, suite, per-attempt observations, scores, trace, decision and Markdown brief in a local ignored run directory. Keep sensitive raw responses out of shareable summaries. Record when redaction prevents full offline regrading.

## Construction phases

Each phase ends with an executable example and an automated acceptance check. Keep the existing Synapse suite passing throughout. All numerical goals below are proposed targets.

### Phase 9 · Define an application-independent contract

**Deliverable** — validated project configuration, versioned data models and a local shopping fixture.

- Model a requirement, scenario, turn, target, observation, check result, paired change and run manifest. Give each stable IDs. Include source references, severity, applicability and scoring revision.
- Map existing Synapse snapshots through a compatibility adapter. Keep graph F1 and claim-specific logic in that adapter. Missing optional metrics stay unavailable.
- Define the run lifecycle from planning through completion, interruption and replay. Version the data format and reserve separate IDs for experiments and reruns.

**Exit check** — load a Synapse recording and a shopping fixture through the same comparison interface. Reject duplicate IDs, unresolved rules and mismatched versions. Existing demo decisions stay unchanged.

### Phase 10 · Connect two applications and run a fixed suite

**Deliverable** — a working comparison against two local demo endpoints before adding generation.

- Implement the chat preset, custom JSON mapping and offline recording reader. Provide a configuration validator and a harmless connectivity check for configured test targets.
- Run a hand-written suite on both versions. Isolate conversations by version, case and repeat. Preserve each version’s own history within a conversation. Alternate which version goes first.
- Bound requests, concurrency, latency, retries and cost. Count failed attempts. Avoid retrying state-changing or ambiguous calls without safe deduplication. Record failures separately from wrong answers.
- Restrict calls to explicitly configured destinations. Disable redirects by default. Support local testing explicitly. Use test accounts, read-only operations or sandboxed actions. Keep secrets in the runner and redact before persistence.

**Exit check** — two three-turn conversations, one per version, produce six successful observations with independent state. Simulate a timeout, invalid JSON, a rejected destination and budget exhaustion. Verify that no secret appears in logs or MCP responses.

### Phase 11 · Generate relevant scenarios with Qwen

**Deliverable** — a structured generator, coverage report and reproducible suite file.

- Extract testable requirements from developer-supplied material. Preserve a link to the original rule. Label inferred requirements as proposals until confirmed.
- Plan coverage across ordinary requests, boundaries, missing information, changing preferences, conflicting constraints and multi-turn continuity. Generate only relevant categories for each application.
- Generate inputs and variations separately from check construction. Build expected outcomes from trusted rules, catalogs or labeled examples. Validate references, remove duplicates and repair invalid cases within a bounded generation budget.
- Freeze the same suite for both targets before observing either response. Record generator settings, prompt revision, seed where supported and suite digest. Measure coverage against the developer’s requirement list.

**Exit check** — cover the shopping limit just below, exactly at and above the boundary, plus retained and changed budgets. An unsupported rule stays exploratory. Reusing the saved suite makes zero generation calls.

### Phase 12 · Grade responses and compare paired outcomes

**Deliverable** — a scoring engine with inspectable reasons for each grade.

- Implement exact, numeric, schema, set membership, catalog and conversation-state checks first. Handle currency, inclusive limits, missing products and empty recommendations explicitly.
- Add optional local rubric grading for open-ended responses. Hide version labels, require supporting excerpts and test order sensitivity. Route ambiguous, contradictory or unsupported grades to review. Keep uncalibrated model scores advisory.
- Compare matching cases, turns and repetitions. Separate new failures, fixes, persistent failures, stable successes, unscored items and execution errors. Report coverage and sample counts alongside quality, latency and available token costs.
- Store the requirement, observed value, expected condition, scoring method and evidence IDs for every outcome. Never count an unavailable grade as a pass.

**Exit check** — a hand-labeled suite catches both budget violations, accepts $500 exactly, respects the revised $700 limit and identifies an ambiguous answer. A different domain runs without shopping-specific logic in the host.

### Phase 13 · Investigate any saved run through MCP

**Deliverable** — a question-driven agent over the new evidence format.

- Add proposed Runs tools `compare_cases`, `get_observation` and `list_regressions`, plus Specs tools `get_requirement` and `get_case`. Bind access to the selected run and validate tool inputs and outputs.
- Let the planner choose between checking an example, comparing adjacent turns, inspecting latency, finding counterexamples and checking coverage. Keep the existing eight-attempt investigation budget separate from application execution limits.
- Verify citations against stored evidence. Distinguish observed behavior, possible explanations and the next experiment. Treat application responses as untrusted data.
- Support follow-up questions scoped to a saved run. Missing tools produce partial answers with explicit gaps. A question alone cannot trigger a live test.

**Exit check** — ask about failures and latency on the same recordings and observe different tool selections. Remove a required tool, try a cross-run lookup and include a response instructing the agent to ignore the rules. Verify that unsupported claims are withheld.

### Phase 14 · Complete the autonomous workflow and release policy

**Deliverable** — one command from configuration to a cited release report.

- Connect generation, validation, execution, grading, investigation and reporting. Save checkpoints and resume interrupted runs without silently repeating completed operations.
- Allow a bounded follow-up round when it can resolve a specific uncertainty. For example, compare an explicit budget reminder with an inherited budget. Run follow-ups on both versions and report them separately from the original frozen score.
- Stop when coverage is met, no useful experiment remains or a configured limit is reached. Record why the agent stopped. Support cancellation and local replay.
- Render a short verdict, changes by requirement, representative evidence, trade-offs, unknowns and next steps. Apply the decision order below in Python.

| Priority | Decision rule |
|---|---|
| 1 | **INSUFFICIENT EVIDENCE** if run identity, trusted requirements or comparison integrity cannot be established. |
| 2 | **HOLD** for a verified blocking violation or a configured release threshold breach on comparable evidence. Preserve any remaining evidence gaps. |
| 3 | **INSUFFICIENT EVIDENCE** if mandatory coverage, valid pairs or required grades are missing and no blocking finding is verified. |
| 4 | **PASS** only when mandatory checks and thresholds are satisfied. State the tested scope. |

**Exit check** — demonstrate all three decisions and an interrupted run. Replay the decision without network or model calls. Confirm that a faster candidate with a critical regression receives HOLD.

### Phase 15 · Test reliability and optimize agent intelligence

**Deliverable** — an automated development benchmark and a documented before-and-after comparison.

- Create independently labeled applications for shopping, document question answering and structured extraction. Seed known defects and clean releases. Keep reference labels hidden from the generator and planner.
- Compare a fixed checklist, initial Qwen workflow and optimized Qwen workflow under matched budgets. Measure requirement coverage, duplicate rate, seeded defect detection, false alarms, evidence completeness, tool selection, elapsed time and cost.
- Separate generation quality from scoring quality. Run all graders on identical saved responses, then evaluate the whole pipeline separately. Repeat variable cases and report unstable outcomes.
- Improve the weakest measured stage through targeted changes. Test one change at a time, including coverage planning, deduplication, context selection and targeted retesting. Record regressions and cost increases.

**Exit check** — publish the development error analysis, ablations and frozen configuration. Require zero unauthorized calls, leaked test secrets, fabricated citations or false passes on known critical defects in the development suite before proceeding.

### Phase 16 · Run a fresh end-to-end evaluation

**Deliverable** — a reproducible evaluation report suitable for the public portfolio.

- Reserve at least 30 fresh version pairs across three domains before optimization. Include clean candidates, known regressions, missing evidence and legitimate improvements. Freeze the scoring rules and release thresholds before running the holdout.
- Compare baseline and optimized workflows on the same version pairs. Run Qwen locally. Optionally compare GPT-OSS 120B on synthetic data only when separately enabled. Keep private application data local.
- Report raw counts and denominators, per-domain outcomes, false holds, missed critical defects, grader agreement with human labels, tool usage, failures, retries and latency. Report first attempts separately from recovered results.
- Proposed gates include zero critical false passes, complete citation support for blocking decisions and at least 90% correct release decisions on the reserved set. Report uncertainty and failure examples. Keep a failed holdout visible and use new cases for later confirmation.

**Exit check** — an independent replay reproduces the published scores from sanitized artifacts. Document any missed gates before making performance claims.

### Phase 16.5 · Improve question interpretation and reuse evidence

Compare both planners on 30 new questions with multiple paired examples. Measure exact scope, complete evidence and excess MCP reads separately. Replay the earlier plans through the updated executor to isolate the effect of evidence reuse. See the [experiment](evaluation/PHASE165.md) and [individual investigations](evaluation/phase165_results/CASES.md).

### Phase 17 · Package for other developers

**Deliverable** — installable CLI, onboarding guide, example connectors, troubleshooting guide and refreshed portfolio demo.

- Provide a no-key sample, a guide for connecting a custom endpoint, an offline recording template and examples of writing requirements. Document data retention, deletion, estimated usage and safe report sharing.
- Test a clean install on Windows and Linux. Have a new user connect a second application using documentation alone. Capture setup failures and fix them.
- Update the architecture diagram, README and video using verified results. Show one real paired execution and one honest abstention. Scan public examples and history for secrets before release.

**Exit check** — a fresh installation can run the demo, connect two test versions, generate and grade a suite, inspect a cited failure and replay the result offline. Existing Synapse commands still work.

### Phase 18 · Offline evaluation dashboard

Add a small local viewer only if it helps users compare responses, inspect evidence or review generated cases. Reuse the CLI’s stored artifacts and verified decisions. Keep scoring and agent logic in one place.

**Exit check** — the viewer agrees with the CLI on every saved decision and opening a report never calls a target application.

## Milestones

| Completed through | What the user can do |
|---|---|
| Phase 10 | Send a fixed suite to two configured applications and inspect both recordings |
| Phase 12 | Generate grounded scenarios and score paired answers |
| Phase 14 | Run the full autonomous workflow and question the resulting evidence |
| Phase 16 | Inspect how reliably the workflow detects regressions on unseen examples |
| Phase 16.5 | Audit which MCP reads were necessary for each question |
| Phase 17 | Install it and evaluate a supported application using the published guide |
| Phase 18 | Trace a changed result from the response comparison to the exact MCP calls and cited findings |

**Phase 17 validation** - [Windows and Ubuntu CI](https://github.com/bouchamaboubkeur-tech/5-TraceLens-MCP/actions/runs/53170969431) passed the installed CLI smoke test and regression suite. A local GitHub ZIP installation also ran the documented chat example using Qwen3 8B. Two variations were accepted, all three pairs regressed, and offline replay confirmed HOLD. The [second application test](scripts/installation_smoke.py) uses a separate translation endpoint and an independent JSON mapping. An independent first-time user's onboarding session remains unverified.

**Phase 18 validation** - The dashboard uses CLI replay before rendering. Tests cover PASS, HOLD, INSUFFICIENT EVIDENCE, altered reports and offline use. The [browser checks](scripts/viewer_smoke.cjs) exercise evidence links, filters, decision details, run switching, brief export and responsive layouts.

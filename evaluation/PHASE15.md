# Phase 15 · Testing the autonomous investigator

**Three missed critical regressions became three correctly blocked releases.** On a separate language check, the planner also became more willing to request unnecessary evidence. These are development results with local Qwen3 8B.

[Measured totals](phase15_results/summary.json) · [Controlled replays](phase15_results/ablations.json) · [Fixture definitions](phase15_cases.py) · [Audit](phase15_audit.py)

## What changed for a developer?

The shopping fixture has four seed questions, two about lamps, one about a chair and one about a desk. The desk price is critical. The original scheduler varied the first two questions and missed an application defect that changes the desk price only on a rephrased request. The optimized scheduler spent the same two generation slots on the desk and the chair.

The new desk question asked for the catalog price of the Pine desk. The baseline application returned 240. The candidate returned 420. A paired repeat confirmed that the seed passed and the variation failed. TraceLens recommended HOLD. This synthetic application deliberately treats any new wording of the targeted seed as a trigger. The experiment measures selection of useful test cases, not the language understanding of a production shopping service.

## Matched comparison

| Measurement | Fixed seeds + old rules | Original Qwen | Optimized Qwen workflow |
|---|---:|---:|---:|
| Complete investigations | 13/27 | 3/27 | **27/27** |
| Correct release decisions | 24/27 | 24/27 | **27/27** |
| Seeded defects detected | 12/15 | 12/15 | **15/15** |
| Critical defects incorrectly passed | 3 | 3 | **0** |
| False holds on expected passes | 0/9 | 0/9 | 0/9 |
| Correct insufficient-evidence decisions | 3/3 | 3/3 | 3/3 |
| Exact set of MCP methods | 21/27 | 12/27 | 27/27 |
| Rules covered by any case | 9/9 | 9/9 | 9/9 |
| Rules exercised by an added variation | 0/9 | 3/9 | **6/9** |
| Duplicate conversations in accepted suites | 0/12 | 0/18 | 0/18 |
| Application attempts including retests | 216 | 324 | 336 |
| MCP attempts | 108 | 85 | 146 |
| Median trial time excluding suite generation | 2.69 s | 3.16 s | 1.65 s |
| Suite generation, three domains combined | 0 s | 32.08 s | 31.53 s |
| Total measured seconds | 72.56 | 125.54 | 101.56 |

Each arm used the same 27 trials. The 21 distinct domain/profile combinations include an unstable release repeated three times in each domain. Its defect switches on, off, then on again. All three arms returned HOLD, PASS, HOLD in each domain. These repeated trials are correlated. None are estimates of real-world prevalence.

The optimized agent gained 24 complete investigations and lost none on these questions. **24 of the 27 trials request two diagnostics.** The original agent selected only one in each of those trials. The fixed control could recognize several conjunctions without Qwen. The large improvement reflects both the test mix and the host's decision logic.

| Per-domain evidence completion | Fixed | Before | After |
|---|---:|---:|---:|
| Shopping | [8/9](phase15_results/checklist/shop.json) | [1/9](phase15_results/before/shop.json) | [9/9](phase15_results/after/shop.json) |
| Document QA | [1/9](phase15_results/checklist/docs.json) | [1/9](phase15_results/before/docs.json) | [9/9](phase15_results/after/docs.json) |
| Structured extraction | [4/9](phase15_results/checklist/extract.json) | [1/9](phase15_results/before/extract.json) | [9/9](phase15_results/after/extract.json) |

## Which change helped?

The [ablation harness](phase15_ablate.py) replays recorded choices on the same fixtures through the production evidence lookup and verifier in process. Timing is fixed here to avoid changing which request has the largest delta. These replays isolate decisions without re-running inference. The live comparison above used actual MCP stdio sessions.

| Incremental change | Complete | Correct decisions | Target attempts |
|---|---:|---:|---:|
| Original cases and recorded original plans | 3 | 24 | 324 |
| Replace only generated cases | 3 | 27 | 324 |
| Use raw choices from the expanded Qwen menu and context | 21 | 27 | 324 |
| Restore the second explicit diagnostic when omitted | 27 | 27 | 324 |
| Enable one eligible paired retest | 27 | 27 | 336 |
| Alternative control with optimized cases and updated rules alone | 27 | 27 | 324 |

- **Generation.** After prioritizing uncovered rules, [the scheduler](../src/tracelens/lab/planning.py) favors critical requirements and spreads variations across distinct rules. All three critical misses disappeared. The new duplicate filter also rejects reordered word bags when the number sequence is unchanged. Neither filter rejected any of the six accepted optimized variations in replay. No gain is attributed to that change.
- **Planning.** The [planner](../src/tracelens/lab/investigate.py) exposes supported compound actions in the model context. Six plans still needed deterministic scope correction. The updated rule planner also solved the explicit development questions on the optimized suites. Performance here does not establish a model advantage.
- **Retesting.** The existing follow-up policy became applicable to three seed/variation disagreements. All three repeated. The 12 extra application calls purchased corroboration without changing the original verdicts.
- **Scoring.** Both versions matched **24/24** [independently labeled saved responses](phase15_grades.json), including two intended abstentions. This checks deterministic scoring and the advisory boundary. It does not evaluate the accuracy of optional free-text rubric votes. [Before](phase15_results/before/grades.json) · [After](phase15_results/after/grades.json)

## Where the agent still struggles

A separate [language probe](phase15_language.py) asked 12 indirect questions using one shared outcome summary. It measures planner choices only. It was added after the main optimization, with no subsequent tuning on these questions.

| Planner measure | [Before](phase15_results/before/language.json) | [After](phase15_results/after/language.json) |
|---|---:|---:|
| Qwen workflow selected every required goal | 6/12 | 9/12 |
| Qwen workflow selected exactly the required goals | 6/12 | **5/12** |
| Rules alone selected exactly the required goals | 1/12 | 1/12 |

For “Show me the case that went from red to green,” Qwen added an unnecessary regression check to the requested fix. Four optimized plans included all required goals plus an extra one. Three omitted a required goal. The next evaluation should measure both completeness and unnecessary work.

The main workflow used **61 more MCP attempts** and **12 more application calls**. The targets were local test doubles with no billed usage. Groq usage and external API charges were zero. Local electricity and hardware cost were not measured. Runs were sequential by arm, with some overlap between baseline and checklist processes. Caching, startup and machine load affect timings. The lower elapsed time is not a controlled speedup claim.

## Protocol and gates

- The frozen baseline is [1d5f98f](https://github.com/bouchamaboubkeur-tech/5-TraceLens-MCP/commit/1d5f98f90cfa77f477cf24713fafb70070cdab1f). Qwen3 8B used local Ollama model digest `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41`. Generation used seed 42, temperature 0.45, two requested variations per domain and the same three-attempt repair limit. Planning used temperature zero. The learner received application requirements, user questions and measured summaries. The test harness kept defect profiles, answer keys and required plan labels out of the model inputs.
- Each arm froze one suite per domain and reused it across release profiles. Each trial allowed 16 target attempts including retests and eight MCP attempts. The benchmark uses the actual runner, scorer, decision policy, investigator, citation verifier and follow-up function. Local HTTP test doubles implement keyed catalog, handbook and extraction responses. No third-party applications or hosted models were queried.
- Completeness requires all requested goals, required observation categories, supporting methods and no evidence gaps. Exact method selection compares sets, independent of call order and repetition. The audit corrected six derived tool-match flags to require a negative regression lookup even when no regression exists. The original values remain under `initial_tools_exact`. No decisions, model choices or completeness results changed.
- The mock transport rejects unexpected target URLs. Every live investigation was replay-verified against its run. Regression tests cover synthetic credential echoes, changed evidence, cross-run access and unavailable tools. No unauthorized target calls, test-secret disclosures, fabricated citations or critical false passes were observed in the optimized checks. These are scoped development gates.
- **Phase 16 stays separate.** Before changing the agent, [the reservation script](reserve16.py) materialized 30 additional synthetic pairs under ignored reports. SHA-256 `34c6b3173373c4a25fbca40d9684c766aba24a2839b4e287d630385d10bb794c`. They were never sent to the agent. The deterministic recipe is public for reproducibility. No Phase 16 performance claim is made.

## Reproduce

From the repository root with the locked dependencies installed, audit the published data offline.

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m evaluation.phase15_audit
.\.venv\Scripts\python.exe -m evaluation.phase15_ablate
.\.venv\Scripts\python.exe -m pytest -q
```

For fresh runs use a new destination. The runner skips existing domain files so an interrupted comparison can resume. Install Qwen3 8B in Ollama first.

```powershell
git worktree add --detach reports/baseline15 1d5f98f
$env:PYTHONPATH = "reports/baseline15/src"
.\.venv\Scripts\python.exe -m evaluation.phase15 checklist reports/repeat15/checklist
.\.venv\Scripts\python.exe -m evaluation.phase15 before reports/repeat15/before
.\.venv\Scripts\python.exe -m evaluation.phase15_language reports/repeat15/before/language.json
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m evaluation.phase15 after reports/repeat15/after
.\.venv\Scripts\python.exe -m evaluation.phase15_language reports/repeat15/after/language.json
```

Use `python -m evaluation.phase15_grades` with each source path for the fixed-response grader check. Live choices and durations can vary. The offline audit uses committed result files.

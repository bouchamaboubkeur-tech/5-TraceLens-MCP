# Phase 7.5 · Does explicit evidence planning improve the agent?

**Yes, on this fresh diagnostic set.** With the same 24 questions, Qwen3 8B went from 11 complete answers to 22. GPT-OSS 120B went from 13 to 23. Both planners used the same deterministic verifier and the same eight-attempt tool budget. The main improvement came from giving the agent a way to request the right combination of evidence.

[Every question and action](phase75_results/QUESTIONS.md) · [Method and reproduction](PHASE75_METHOD.md) · [Metrics](phase75_results/summary.json) · [Live Synapse example](demo/compound/brief.md)

## Before and after

| Measurement | Qwen before | Qwen after | Groq before | Groq after |
|---|---:|---:|---:|---:|
| Complete investigations | 11/24 | **22/24** | 13/24 | **23/24** |
| Completion rate | 45.8% | **91.7%** | 54.2% | **95.8%** |
| Exact evidence scope | 8/24 | **20/24** | 11/24 | **23/24** |
| Correct policy decisions | 24/24 | 24/24 | 24/24 | 24/24 |
| Median elapsed time | 304 ms | 268 ms | 391 ms | 231 ms |
| p95 elapsed time | 349 ms | 314 ms | 612 ms | 708 ms |
| Tool attempts, including retries | 135 | 151 | 139 | 149 |
| Input tokens | 3,870 | 5,787 | 6,509 | 10,003 |
| Output tokens | 172 | 166 | 1,969 | 1,418 |

A complete investigation supplies all required observations. Exact scope also requires avoiding unnecessary diagnostic categories. The host decides whether to hold a release, so a correct decision alone gives little evidence of reasoning ability. All 24 questions in this evaluation required model selection.

- **Qwen** gained 11 cases and lost none on completeness, a 45.8 percentage point increase. Exact scope improved on 14 cases and regressed on two.
- **GPT-OSS** gained 11 cases and lost one on completeness, a 41.7 percentage point increase. Exact scope improved on 13 cases and regressed on one.
- **Head to head after optimization**, both passed 21 questions. GPT-OSS alone passed two and Qwen alone passed one. A one-question difference on six related snapshots is too small to rank the models generally.

The comparison uses completed responses. On Groq, one baseline request for Continuity 4 returned no model output. The original host recorded a generic provider error and the adapter retained the previous request's HTTP 200 status. The logging bug was corrected and the unanswered request was repeated with an identical input fingerprint. It passed. Including the missing response as a first-attempt failure gives Groq **12/24 before** and **23/24 after**. Both original and replacement records remain in the [Groq log](phase75_results/groq/rows.jsonl). No wrong model answer was replaced. [Qwen log](phase75_results/qwen/rows.jsonl)

## What improved

| Four questions per family | Qwen before → after | GPT-OSS before → after |
|---|---:|---:|
| New, fixed or shared discrepancy | 3 → 4 | 4 → 4 |
| Performance and retries | 4 → 4 | 3 → 3 |
| Claim plus timing | 0 → 3 | 1 → 4 |
| Consecutive turns | 2 → 3 | 3 → 4 |
| Explicit exclusions | 2 → 4 | 2 → 4 |
| Two different claim changes | 0 → 4 | 0 → 4 |

For example, “What did we fix, and how did the slowest requests compare?” requires a baseline claim, a reference claim and two timing lookups. The original routing logic sent both agents to timing alone. The new planner selected **fixed + timing** for both, then the host verified all four reads.

### How much was better routing?

The [action enumeration](phase75_results/capacity.json) tried every permitted choice offline. The original host could fully answer only **16/24** questions even with perfect model choices. It could not express several compound requests, and its keyword rules sometimes forced an unwanted measurement. The replacement can express all 24.

Both systems solved all eight previously unreachable questions. On the other 16, Qwen improved from **11 to 14**, and GPT-OSS improved from **13 to 15**. This separates expanded capability from performance on tasks the old system could already solve. The experiment changes the menu, prompt and routing policy together, so it cannot isolate each contribution.

## Remaining mistakes and trade-offs

- Qwen collected only timing when asked for a regression and a performance comparison. It also chose timing instead of checking the next turn on a continuity question. Two more answers included an unnecessary new discrepancy alongside a requested shared one.
- GPT-OSS regressed on a request for retry counts. It chose a shared discrepancy instead of the slowest requests. The improvement in the performance family on one other question hides this regression in the aggregate.
- Both used more input tokens and more tool reads. The longer plan description and additional lookups buy broader coverage. Groq's median fell while its p95 increased. The timed trials used local fixture replay, excluded inter-request pacing and ran once per condition. They do not establish a general speed advantage.
- In separate live Qwen checks on the original Synapse servers, the agent successfully paired new and shared discrepancies. A question about continuation on the following turn returned just the first observation. Completing the chosen plan does not guarantee that the model understood every part of the question.

## Verification and recommendation

All 96 completed decisions were replayed offline and through two MCP stdio fixture servers. The audits checked prompt equivalence within each planner across providers, tool dispatch, evidence keys, timing values, paired scores and the eight-attempt cap. The 108 original Phase 7 records also reproduced. The repository test suite passed 86 tests.

**Use the new planner by default.** Keep Qwen for the local demo and GPT-OSS for optional comparisons. The next experiment should test whether the agent can independently notice an omitted request before it stops. Measure that on unseen cases and keep the current failures as regression fixtures.

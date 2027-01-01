# Phase 16.5 · Investigation quality and MCP efficiency

TraceLens now uses the verified overview to answer timing questions and locate regressions. It requests detailed observations and specifications when the answer needs them. A revised planner supports two additional combinations and checks for missing or unnecessary goals.

**Qwen became more precise while completing the same number of investigations.** Groq returned 30 baseline answers and 11 optimized answers. Two requests hit a rate limit and 17 were skipped to avoid a long wait. Only questions with successful responses in both versions count below. No fallback is credited to a model.

| Measure | Qwen before | Qwen after | GPT-OSS before | GPT-OSS after |
|---|---:|---:|---:|---:|
| Paired questions | 30 | 30 | 11 | 11 |
| Raw model choice exact | 9 | 17 | 9 | 7 |
| Complete with verified evidence | 26 | 26 | 9 | 9 |
| Exact after scope correction | 13 | 25 | 9 | 9 |
| Exact two-goal questions | 9/12 | 11/12 | 3/4 | 4/4 |
| MCP attempts | 155 | 105 | 59 | 42 |
| Excess reads | 50 | 2 | 17 | 2 |
| Missing required reads | 6 | 8 | 2 | 4 |
| Median investigation time (ms) | 483 | 369 | 325 | 419 |
| P95 investigation time (ms) | 708 | 564 | 552 | 698 |

## What explains the savings?

Replaying the baseline plans with evidence reuse alone cut calls from 155 to 123 for Qwen and 59 to 49 for GPT-OSS. The cited findings stayed the same. The remaining differences reflect changed planning, including missed goals. On questions completed in both versions, calls fell from **110 to 77** for Qwen (23 questions) and **35 to 29** for GPT-OSS (seven questions). Fewer calls did not guarantee faster responses on Groq.

## Direct comparison on the same 11 questions

Qwen moved from 3 to 8 exact answers and from 61 to 40 calls. GPT-OSS held at 9 exact answers and went from 59 to 42 calls. Both finished with nine complete answers. Ten questions concern venue admission and one concerns enrollment. This small, uneven subset cannot establish a general model ranking.

Both optimized agents correctly combined a persistent failure and timing in venue-126. Both missed the passing control in campus-119. GPT-OSS misread a repair as a persistent issue in venue-124. Qwen missed the shared failure in venue-130. Across all 30 cases Qwen gained three complete answers and lost three others. Two losses involved passing controls and the third involved a fix. Interpreting indirect comparison requests remains a priority.

[Trial ledger](phase165_results/CASES.md) · [Metrics](phase165_results/summary.json) · [Protocol and limitations](PHASE165_METHOD.md) · [Offline audit](phase165_audit.py)

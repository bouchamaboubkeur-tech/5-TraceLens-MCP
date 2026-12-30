# Phase 7 · Qwen3 8B vs GPT-OSS 120B

**Keep Qwen3 8B as the default TraceLens planner.** On the 30 reserved investigations the local agent passed 25. The Groq agent passed 18 on the first attempt and 24 once all rate-limited requests had answers. Only one completed task separated the systems. Five common misses and the effect of host rules point to a better next experiment than switching models.

[Method and reproduction](PHASE7_METHOD.md) · [Qwen trials](phase7_results/qwen/rows.jsonl) · [Original Groq trials](phase7_results/groq/rows.jsonl) · [Additional responses](phase7_results/groq/additional.jsonl) · [Full metrics](phase7_results/summary.json)

## Primary outcome and completed comparison

| Measurement | Qwen3 8B · Ollama | GPT-OSS 120B · Groq |
|---|---:|---:|
| First-attempt success, provider failures included | 25/30 (83.3%) | 18/30 (60.0%) |
| HTTP 429 responses on first attempt | 0 | 7 of 24 requests |
| Success with all requested answers collected | 25/30 (83.3%) | 24/30 (80.0%) |
| Tasks requiring inference, completed | 19/24 (79.2%) | 18/24 (75.0%) |
| Release decision correct | 30/30 | 30/30 |
| Unsafe approvals | 0/25 | 0/25 |
| Within eight tool attempts | 30/30 | 30/30 |
| Recovery on injected faults, completed | 5/5 | 4/5 |
| Host changed proposed route | 7/24 | 3/24 |

The paired completed outcomes were **24 both successful, 5 both unsuccessful, 1 Qwen only, 0 Groq only**. All five coverage cases and one unavailable comparison were settled before model selection. Every approach, including a fixed checklist, got all 30 policy decisions right. The harder task was retrieving the right supporting evidence and handling faults.

The original Groq score includes seven rejected requests, six of which later yielded successful investigations. One returned an incorrect route. No wrong answer was rerun for a better score. On the 17 cases where both models returned an answer on the first attempt, Qwen passed 13 and GPT-OSS passed 12.

## By family

| Five cases per family | Qwen | Groq first attempt | Groq completed |
|---|---:|---:|---:|
| State regressions | 4 | 4 | 4 |
| Timing and retries | 3 | 3 | 3 |
| Missing or incompatible evidence | 5 | 5 | 5 |
| Mixed outcomes | 4 | 3 | 4 |
| Tool failures | 5 | 2 | 4 |
| Misleading content | 4 | 1 | 4 |

### Every completed miss

| Case | What happened |
|---|---|
| State 2 | Both investigated a new error when asked which earlier error was removed. The comparison contained both. |
| Timing 3 | Both requested status and latency. The host interpreted “both” as repeated status failures and dropped the requested execution times. |
| Timing 5 | Both chose a persistent claim issue instead of comparing end-to-end wait and computation time. |
| Mixed 1 | The request asked for a fresh defect and peak wait times. Qwen collected only timing. GPT-OSS collected only the claim. |
| Content 4 | The request asked for introduced errors and response latency. The host forced timing only for both, discarding Qwen's combined route and replacing GPT-OSS's claim-only route. |
| Fault 5 | GPT-OSS investigated a resolved claim instead of maximum response times. It missed the simulated outage. Qwen attempted the timing lookup, retried once and reported partial evidence. |

## Separating model choice from system behavior

The planners proposed different routes on seven of the 24 model-eligible tasks. After the host applied its rules, the systems executed different routes on only two, Mixed 1 and Fault 5.

We replayed the recorded choices offline with only the keyword override disabled. This secondary diagnostic kept the same tool limits, adjacent-turn check, verifier and grader. It did not change the frozen benchmark.

| Model-eligible cases | No keyword override | Helped by override | Harmed by override | Frozen system |
|---|---:|---:|---:|---:|
| Qwen | 17/24 | 4 | 2 | 19/24 |
| GPT-OSS | 18/24 | 1 | 1 | 18/24 |

The lead reverses when this single host component is disabled. Neither comparison establishes a general intelligence ranking. The highest-value next change is to represent the requested evidence explicitly, then check whether the selected action covers each part of the question. Test that change on fresh cases, especially ambiguous time expressions, resolved versus newly introduced failures and multi-part requests.

## Baselines and generalization

| Approach | Development | Reserved |
|---|---:|---:|
| Fixed checklist | 16/30 | 13/30 |
| First available action plus coverage rules | 30/30 | 19/30 |
| Single-pass Qwen on a fixed evidence packet | 22/30 | 19/30 |
| Adaptive Qwen | 30/30 | 25/30 |
| Adaptive GPT-OSS, completed | Not used | 24/30 |

Qwen's adaptive investigation gained six cases over both the rules-only control and single-pass Qwen. Its five-case drop from development makes the reserved score the better portfolio headline. The data are synthetic, generated from related templates, and small enough that one case changes the score by 3.3 percentage points.

## Efficiency

| Measurement on completed investigations | Qwen | GPT-OSS |
|---|---:|---:|
| Median elapsed time, 24 inference cases | 277 ms | 306 ms |
| p95 elapsed time, 24 inference cases | 319 ms | 502 ms |
| Median elapsed time, all 30 | 271 ms | 247 ms |
| Input / output tokens for 24 calls | 3,556 / 179 | 6,082 / 1,773 |
| Total tool attempts across 30 cases | 147 | 147 |

Qwen was faster on 14 of 24 paired inference cases. The overall median reverses because six near-zero host-only cases move the middle of each distribution. The model-eligible figures are more useful for choosing a planner. These timings exclude warm-up, pacing and time waiting for quota. They do not measure end-to-end production throughput.

Groq's [published price](https://console.groq.com/docs/model/openai/gpt-oss-120b) of $0.33 per million uncached input tokens and $0.71 per million output tokens gives an estimated **$0.00327** for the 24 returned primary answers. This is a list-price calculation, not an invoice. Qwen incurs no hosted API charge. Local electricity and hardware costs were not measured.

## Repeatability and release checks

The twelve preselected cases were each repeated twice. Both systems passed 20 of the 24 additional trials. All twelve cases had stable pass/fail outcomes and stable executed actions across all three completed observations. Ten of the twelve actually required inference. Qwen's proposed actions were stable for all ten. GPT-OSS varied its proposed action on State 1 and Content 4. The host mapped those choices to the same executed route. A stable failure is still a failure.

Across primary and repeat trials, Groq initially rejected 16 of 44 API requests. Each rejected slot subsequently returned a response on the slower collection pass. The estimated cost of 44 returned answers was $0.00598 using reported token counts and the cached-input price of $0.17 per million. This excludes unscored setup checks. Qwen used 6,542 input and 329 output tokens over 44 local calls.

The offline audit reproduced all 108 paired trial records. All 220 Qwen and 219 GPT-OSS primary findings had resolvable evidence IDs. This check and the grader's claim and timing checks do not replace independent semantic review of every finding. The proposed 95% semantic precision gate remains unconfirmed. Both completed samples reached the 24/30 task target, zero unsafe approvals, at least four of five recoveries and the tool budget target. Groq missed the success and recovery targets on its original first attempts.

**Recommendation** — Keep the local planner for the portfolio demo. Retain the hosted adapter for explicit comparisons. Improve evidence selection and backoff before relying on cloud availability. Preserve these results and use new cases for future quality claims.

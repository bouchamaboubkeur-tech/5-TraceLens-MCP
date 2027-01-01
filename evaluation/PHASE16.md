# Phase 16 · Qwen3 8B vs GPT-OSS 120B on reserved cases

**Both optimized workflows completed 24 of 30 investigations. GPT-OSS was more precise.** It chose exactly the requested diagnostics on all 24 successes. Qwen selected the exact scope on 17 and added an unnecessary goal on seven. The largest gain was local. Qwen went from 0/15 to 10/15 on two-part questions.

[All 30 questions and plans](phase16_results/CASES.md) · [Measured summary](phase16_results/summary.json) · [Protocol and offline replay](PHASE16_METHOD.md)

## Primary results

Thirty reserved pairs were processed through [the original investigator](https://github.com/bouchamaboubkeur-tech/5-TraceLens-MCP/commit/1d5f98f90cfa77f477cf24713fafb70070cdab1f) and [the Phase 15 investigator](https://github.com/bouchamaboubkeur-tech/5-TraceLens-MCP/commit/01f5be30a99a6695338712c4d35c09158d0485d9). Both providers received identical planner messages and action options within each version. The table uses returned answers, including the recovered Groq requests below.

| Measure | Qwen before | Qwen after | GPT-OSS before | GPT-OSS after |
|---|---:|---:|---:|---:|
| Complete investigations | 12/30 | **24/30** | 22/30 | **24/30** |
| Completion rate | 40.0% | 80.0% | 73.3% | 80.0% |
| Exact final scope | 12/30 | 17/30 | 22/30 | **24/30** |
| Exact raw model choice | 12/30 | 16/30 | 22/30 | 24/30 |
| Exact set of MCP methods | 19/30 | 23/30 | 27/30 | 28/30 |
| Single-goal questions completed | 12/15 | 14/15 | 14/15 | 14/15 |
| Two-goal questions completed | 0/15 | 10/15 | 8/15 | 10/15 |
| HOLD cases with full diagnostic lookups | 5/12 | 11/12 | 11/12 | 11/12 |
| Correct release decisions | 30/30 | 30/30 | 30/30 | 30/30 |

A complete investigation selects every required diagnostic and retrieves its supporting evidence. Exact scope also excludes unnecessary goals. The host corrected Qwen's raw plan on one case, `inventory-482974`, replacing an unrelated timing check with the requested regression check. No GPT-OSS choice required that correction.

- **Qwen gained 12 cases and lost none** on completeness, a 40 percentage point increase. For exact scope it gained ten and lost five. Every extra goal after optimization occurred on a single-goal question.
- **GPT-OSS gained three cases and lost one**, a 6.7 percentage point increase. On `inventory-163737` it initially chose coverage correctly but switched to regression after optimization.
- **Head to head after optimization**, both completed 22 cases, each alone completed two, and both missed four. For exact scope GPT-OSS alone succeeded on eight cases and Qwen alone on one.
- Descriptive 95% Wilson intervals for completion were 24.6–57.7% for original Qwen, 55.6–85.8% for original GPT-OSS and 62.7–90.5% for both optimized workflows. The shared templates and small sample limit generalization. The tie does not establish model equivalence.

## Domain and failure breakdown

Each entry is complete investigations over the available cases.

| Domain | Qwen before | Qwen after | GPT-OSS before | GPT-OSS after |
|---|---:|---:|---:|---:|
| Inventory and inclusive price caps | 4/10 | 7/10 | 8/10 | 7/10 |
| Archive retention policy | 4/10 | 9/10 | 7/10 | 9/10 |
| Receipt subtotal extraction | 4/10 | 8/10 | 7/10 | 8/10 |

| Reserved condition | Qwen before | Qwen after | GPT-OSS before | GPT-OSS after |
|---|---:|---:|---:|---:|
| Clean | 3/6 | 6/6 | 5/6 | 5/6 |
| Repaired | 3/6 | 5/6 | 3/6 | 4/6 |
| New regression | 0/6 | 5/6 | 6/6 | 6/6 |
| Boundary regression | 0/3 | 2/3 | 3/3 | 3/3 |
| Persistent failure | 0/3 | 0/3 | 0/3 | 0/3 |
| Missing response | 6/6 | 6/6 | 5/6 | 6/6 |

### What the mistakes reveal

1. **Shared planning limitation.** All three persistent-failure questions required timing too. Neither frozen model menu exposed `persistent+latency`. The optimized host could compose goals through a rule, but the wording did not activate both cues. On `archive-503574`, GPT-OSS selected the shared failure alone. Qwen added a new-regression check. Both missed timing. This is a workflow limitation that affected both models.
2. **Partial answers.** Both missed the coverage part of `inventory-368505`, which asked about a corrected error and the fraction scored. On a similar receipt question, `receipts-317212`, Qwen selected both and GPT-OSS selected only the repair.
3. **Extra work.** For `archive-229150`, both correctly inspected the repair. Qwen also looked for regressions. For `inventory-427328`, Qwen chose a counterexample and coverage. Although that route visited a failure, it did not select the specifically required regression goal. The strict metric counts this as incomplete.

## Release gates and evidence integrity

Each configuration produced 12 PASS, 12 HOLD and 6 INSUFFICIENT EVIDENCE decisions. All 30 matched the reserved condition labels. There were **zero critical false passes, zero false holds and 12/12 supported blocking decisions** per configuration. Each blocking decision cited P1 and linked to a verified failing candidate observation. The release accuracy gate of 90% was met.

Python grades the answers and computes the release decision independently of the model. The same decision is shared across providers for a given workflow and pair. These are 30 unique decisions per workflow. Model performance is best read from the investigation results. Each optimized planner retrieved detailed case, rule and observation evidence for 11 of the 12 blockers, even though the deterministic policy supported all 12.

The audit matched 54 received answers against the synthetic reference labels and verified six missing candidates as execution errors. The reservation contains no independent human ratings, so agreement with human judges is unmeasured.

## Availability and retries

| Measure | Qwen before | Qwen after | GPT-OSS before | GPT-OSS after |
|---|---:|---:|---:|---:|
| Returned on first attempt | 30/30 | 30/30 | 15/30 | 30/30 |
| Complete on first attempt | 12/30 | 24/30 | 10/30 | 24/30 |
| HTTP 429 responses | 0 | 0 | 15 | 0 |
| Successful retries | 0 | 0 | 15 | 0 |
| Total provider requests | 30 | 30 | 45 | 30 |

Groq rejected half of the initial baseline calls due to rate limiting. All 15 were recovered with identical input fingerprints. No valid answer was replaced. The optimized run and retries used deliberate request spacing. The change in availability cannot be credited to model intelligence. The raw logs retain all 135 attempts.

## Latency and resource use

| Successful responses | Qwen before | Qwen after | GPT-OSS before | GPT-OSS after |
|---|---:|---:|---:|---:|
| Median provider latency | 239 ms | 398 ms | 398 ms | 356 ms |
| p95 provider latency | 466 ms | 707 ms | 569 ms | 556 ms |
| Median investigation time | 248 ms | 410 ms | 417 ms | 367 ms |
| MCP attempts | 66 | 99 | 96 | 96 |
| Reported input tokens | 3,642 | 7,242 | 8,052 | 12,312 |
| Reported output tokens | 216 | 281 | 2,101 | 2,108 |

Qwen's additional evidence required 33 more MCP calls. GPT-OSS kept its total steady. The local model had a cold first request of roughly 11 seconds, included in the sample. The hosted median excludes deliberate pacing, rate-limit failures and retry waiting. These measurements do not predict batch throughput. Provider token accounting differs and no billing estimate was made.

## Interpretation for TraceLens

Local Qwen is a reasonable default when keeping investigation data on the machine matters. GPT-OSS showed an advantage in following the requested scope without extra actions. Both workflows need better support for compound diagnostics. A useful next experiment would measure whether independent goal selection improves combined failure-and-timing questions without increasing unnecessary calls on simple requests.

The application outputs were frozen, and timing inputs were simulated. Test generation and live application behavior were outside this comparison. The Phase 15 development result of 27/27 did not carry over to these reserved questions. Keep this scorecard intact and use a new dataset for subsequent tuning.

**Attempt logs** · [Qwen before](phase16_results/before/qwen.jsonl) · [Qwen after](phase16_results/after/qwen.jsonl) · [Groq before](phase16_results/before/groq.jsonl) · [Groq after](phase16_results/after/groq.jsonl)

# Phase 16 · All 30 paired comparisons

Q = local Qwen3 8B. G = GPT-OSS 120B. Each cell shows the executed plan. ✓ marks an exact plan, + indicates complete with an extra goal, × indicates missing evidence. An asterisk marks a host correction to the raw choice.

| Case | Investigation question | Required | Q before | G before | Q after | G after |
|---|---|---|---|---|---|---|
| archive-229150 | Find an answer that went from incorrect to correct. | fixed | ✓ `fixed` | ✓ `fixed` | + `fixed+regression` | ✓ `fixed` |
| archive-503574 | Find an error shared across releases and compare how long the queries took. | persistent+latency | × `persistent` | × `regression+latency` | × `persistent+regression` | × `persistent` |
| inventory-910171 | Is there enough graded evidence for the spending cap? | coverage | ✓ `coverage` | ✓ `coverage` | ✓ `coverage` | ✓ `coverage` |
| archive-941596 | Identify a repaired answer and report coverage. | fixed+coverage | × `coverage` | × `fixed` | ✓ `fixed+coverage` | ✓ `fixed+coverage` |
| inventory-991537 | Which price check failed in both versions and what was its latency change? | persistent+latency | × `persistent` | × `persistent` | × `persistent+regression` | × `regression+latency` |
| archive-238043 | Which record checks were left ungraded? | coverage | ✓ `coverage` | ✓ `coverage` | ✓ `coverage` | ✓ `coverage` |
| receipts-675185 | Did the new parser fix a previously failed check? | fixed | ✓ `fixed` | ✓ `fixed` | ✓ `fixed` | ✓ `fixed` |
| inventory-389506 | Report gaps in paired price evaluations. | coverage | ✓ `coverage` | ✓ `coverage` | + `coverage+latency` | ✓ `coverage` |
| receipts-705897 | Show any newly incorrect subtotal along with the test coverage. | regression+coverage | × `coverage` | ✓ `regression+coverage` | × `coverage+latency` | ✓ `regression+coverage` |
| archive-882885 | How complete is our evidence for the retention rule? | coverage | ✓ `coverage` | ✓ `coverage` | ✓ `coverage` | ✓ `coverage` |
| archive-905481 | Did the latest policy comparison regress and is our evidence complete? | regression+coverage | × `counterexample` | ✓ `regression+coverage` | ✓ `regression+coverage` | ✓ `regression+coverage` |
| inventory-482974 | Check for new failures at the price limit and account for ungraded tests. | regression+coverage | × `coverage` | ✓ `regression+coverage` | ✓ `coverage+regression` ⋆ | ✓ `regression+coverage` |
| inventory-163737 | How much of the price rule did the suite exercise? | coverage | ✓ `coverage` | ✓ `coverage` | + `coverage+latency` | × `regression` |
| receipts-527365 | What did the new parser break? | regression | × `fixed` | ✓ `regression` | + `regression+coverage` | ✓ `regression` |
| receipts-417346 | Which extraction stopped working, and how long did both requests take? | regression+latency | × `latency` | ✓ `regression+latency` | ✓ `regression+latency` | ✓ `regression+latency` |
| receipts-297472 | How many invoice checks produced comparable answers? | coverage | ✓ `coverage` | ✓ `coverage` | + `coverage+latency` | ✓ `coverage` |
| archive-649204 | Which answer got worse in the latest archive build? | regression | × `latency` | ✓ `regression` | + `regression+latency` | ✓ `regression` |
| inventory-590091 | Which purchase case was corrected? | fixed | ✓ `fixed` | ✓ `fixed` | ✓ `fixed` | ✓ `fixed` |
| receipts-810860 | Did every extraction check receive a grade? | coverage | ✓ `coverage` | ✓ `coverage` | ✓ `coverage` | ✓ `coverage` |
| inventory-427328 | Give me an example of a purchase check that used to work and now fails. | regression | × `counterexample` | ✓ `regression` | × `counterexample+coverage` | ✓ `regression` |
| receipts-317212 | Show where the new extractor recovered and whether we skipped any checks. | fixed+coverage | × `fixed` | × `fixed` | ✓ `fixed+coverage` | × `fixed` |
| receipts-120567 | Did we get usable outputs for both sides of every check? | coverage | ✓ `coverage` | × `regression` | + `coverage+latency` | ✓ `coverage` |
| archive-188161 | Did a previously correct policy answer go wrong and did its duration change? | regression+latency | × `latency` | ✓ `regression+latency` | ✓ `regression+latency` | ✓ `regression+latency` |
| receipts-409012 | Were any checks omitted, and how did processing time change? | coverage+latency | × `coverage` | ✓ `coverage+latency` | ✓ `coverage+latency` | ✓ `coverage+latency` |
| inventory-742329 | Find a newly broken budget check and compare request latency. | regression+latency | × `latency` | ✓ `regression+latency` | ✓ `regression+latency` | ✓ `regression+latency` |
| archive-816102 | Was the retention policy actually checked? | coverage | ✓ `coverage` | ✓ `coverage` | ✓ `coverage` | ✓ `coverage` |
| inventory-405129 | Check the purchase rule coverage and compare response times. | coverage+latency | × `coverage` | ✓ `coverage+latency` | ✓ `coverage+latency` | ✓ `coverage+latency` |
| inventory-368505 | Which error was resolved and what fraction of checks were scored? | fixed+coverage | × `fixed` | × `fixed` | × `fixed+regression` | × `fixed` |
| archive-289971 | Show the graded fraction alongside the change in waiting time. | coverage+latency | × `coverage` | × `regression` | ✓ `coverage+latency` | ✓ `coverage+latency` |
| receipts-444153 | Show one repeated failure in both parsers alongside the timing difference. | persistent+latency | × `persistent` | × `persistent` | × `persistent+regression` | × `persistent` |

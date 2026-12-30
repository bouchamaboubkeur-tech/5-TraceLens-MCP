# HOLD | replay | v2 -> v3

Status [E2] 10/12 → 8/12 (-16.67 pp)

Entity / relationship F1 [E2] 1.0 / 1.0 → 1.0 / 1.0

Visible p95 [E2] 1466.03 → 1481.75 ms

Completion [E2] 12/12 → 12/12

Added [E3] nova:5 active claims, nova:6 active claims

Resolved [E3] none

Persistent [E3] atlas:3 active claims, nova:4 active claims

v3 nova:5 [E4, E5] observed instead: nova budget 350 EUR (fact, active). Expected: nova budget 350 EUR (constraint, active).

Replay affected cases with one controlled change at a time. These observations do not establish cause.

## Qwen interpretation (unverified)

The first newly failing turn shows a discrepancy in the category of the "nova budget 350 EUR" claim. The observed category is "fact, active," while the expected category is "constraint, active." No other categories or metrics show differences between observed and expected values.
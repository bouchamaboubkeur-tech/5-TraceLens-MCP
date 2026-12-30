# HOLD | replay | v2 -> v3

Status [E2] 10/12 → 8/12 (-16.67 pp)

Entity / relationship F1 [E2] 1.0 / 1.0 → 1.0 / 1.0

Visible p95 [E2] 1466.03 → 1481.75 ms

Completion [E2] 12/12 → 12/12

Added [E3] nova:5 active claims, nova:6 active claims

Resolved [E3] none

Persistent [E3] atlas:3 active claims, nova:4 active claims

v2 slowest [E4] nova:4 visible 1466.03 ms, inference 1068.35 ms

v3 slowest [E5] atlas:5 visible 1481.75 ms, inference 1078.44 ms

Replay affected cases with one controlled change at a time. These observations do not establish cause.

## Qwen interpretation (unverified)

The v3 run had the larger visible latency at its slowest turn, with 1481.75 ms compared to v2's 1466.03 ms. The inference time for v3 was 1078.44 ms, which is slightly higher than v2's 1068.35 ms.
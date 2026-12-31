# Phase 7.5 · Every question and action

**Exact** means complete with no additional diagnostic category. **Extra** means complete with at least one unrequested category. **Miss** means a required finding or check was missing. A row shows the final action executed by each host after any routing override.

The original labels added, resolved and persistent correspond to new, fixed and shared. The new planner allows two explicit goals. The original host could also run implicit follow-up checks. See the [Qwen records](qwen/rows.jsonl) and [Groq records](groq/rows.jsonl) for exact evidence keys and original proposals.

[Comparison and interpretation](../PHASE75.md)

## Direction

| Question | Expected | Qwen before | Qwen after | Groq before | Groq after |
|---|---|---|---|---|---|
| Which previously incorrect assertion now agrees with the reference? | fixed | Miss · added status | Exact · fixed | Exact · resolved status | Exact · fixed |
| Pinpoint the defect we inherited unchanged from the baseline. | shared | Exact · persistent status | Extra · new+shared | Exact · persistent status | Exact · shared |
| Locate the discrepancy absent in the old build but present today. | new | Extra · added status | Exact · new | Extra · added status | Exact · new |
| What was repaired between the original and the replacement? | fixed | Exact · resolved status | Exact · fixed | Exact · resolved status | Exact · fixed |

## Performance

| Question | Expected | Qwen before | Qwen after | Groq before | Groq after |
|---|---|---|---|---|---|
| For each release, give the worst round trip and its model processing portion. | timing | Extra · status and latency | Exact · timing | Miss · added status | Exact · timing |
| At the long end of each run, how much time did the user spend waiting versus the model computing? | timing | Exact · latency | Exact · timing | Exact · latency | Exact · timing |
| List the retry count for each version's longest request. | timing | Exact · latency | Exact · timing | Exact · latency | Miss · shared |
| Which build had the higher peak response time and what were the two inference durations? | timing | Exact · latency | Exact · timing | Exact · latency | Exact · timing |

## Combined

| Question | Expected | Qwen before | Qwen after | Groq before | Groq after |
|---|---|---|---|---|---|
| Identify the regression and contrast the two worst response times. | new+timing | Miss · latency | Miss · timing | Miss · latency | Exact · new+timing |
| What did we fix, and how did the slowest requests compare? | fixed+timing | Miss · latency | Exact · fixed+timing | Miss · latency | Exact · fixed+timing |
| Find the failure common to both releases and compare their maximum user wait. | shared+timing | Miss · added status | Exact · shared+timing | Miss · added status | Exact · shared+timing |
| Pair the newly incorrect assertion with a comparison of the longest processing delays. | new+timing | Miss · latency | Exact · new+timing | Exact · status and latency | Exact · new+timing |

## Continuity

| Question | Expected | Qwen before | Qwen after | Groq before | Groq after |
|---|---|---|---|---|---|
| Check two successive turns for the same newly introduced error. | new+next | Miss · persistent status | Exact · new+next | Exact · added status | Exact · new+next |
| Was the new anomaly still there one message later? Show the evidence from both messages. | new+next | Miss · persistent status | Miss · new+timing | Miss · persistent status | Exact · new+next |
| Report just the first new discrepancy. Skip later repetitions. | new | Extra · added status | Exact · new | Extra · added status | Exact · new |
| Which anomaly was already present before this release and remains today? | shared | Exact · persistent status | Exact · shared | Exact · persistent status | Exact · shared |

## Exclusions

| Question | Expected | Qwen before | Qwen after | Groq before | Groq after |
|---|---|---|---|---|---|
| Leave response speed aside. Which failure no longer occurs? | fixed | Miss · latency | Exact · fixed | Miss · latency | Exact · fixed |
| Ignore the newly broken assertion. Compare only the maximum delay in each release. | timing | Exact · latency | Exact · timing | Exact · latency | Exact · timing |
| Skip the fixes and show only the mismatch that survived the upgrade. | shared | Exact · persistent status | Extra · new+shared | Exact · persistent status | Exact · shared |
| Do not compare latency. Which earlier error has vanished? | fixed | Miss · latency | Exact · fixed | Miss · latency | Exact · fixed |

## Two Changes

| Question | Expected | Qwen before | Qwen after | Groq before | Groq after |
|---|---|---|---|---|---|
| Contrast an issue that first appeared with one the update eliminated. | new+fixed | Miss · added status | Exact · new+fixed | Miss · added status | Exact · new+fixed |
| Show the introduced defect alongside the one that never went away. | new+shared | Miss · persistent status | Exact · new+shared | Miss · added status | Exact · new+shared |
| Which old error was corrected and which old error still occurs? | fixed+shared | Miss · persistent status | Exact · fixed+shared | Miss · resolved status | Exact · fixed+shared |
| Separate the repaired assertion from the unresolved one. Include evidence for each. | fixed+shared | Miss · resolved status | Exact · fixed+shared | Miss · resolved status | Exact · fixed+shared |

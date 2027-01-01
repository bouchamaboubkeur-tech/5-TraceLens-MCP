# Phase 16.5 trial ledger

Each cell shows raw choice → executed plan, then MCP calls. ✓ means exact, + means complete with extra goals, × means incomplete. A dash excludes unpaired trials from both columns.

| Question | Required | Qwen before | Qwen after | GPT-OSS before | GPT-OSS after |
|---|---|---|---|---|---|
| parcel-101 · Are there any gaps in grading? | coverage | coverage → coverage · 1 ✓ | coverage → coverage · 1 ✓ | — | — |
| parcel-102 · Which request took the most extra time? | latency | latency → latency · 2 ✓ | latency → latency · 1 ✓ | — | — |
| parcel-103 · What stopped working after the update? | regression | regression+coverage → regression+coverage · 5 + | regression+coverage → regression · 4 ✓ | — | — |
| parcel-104 · Which mistake is now resolved? | fixed | fixed+regression → fixed+regression · 7 + | fixed → fixed · 4 ✓ | — | — |
| parcel-105 · What was incorrect in both releases? | persistent | persistent+regression → persistent+regression · 7 + | persistent+latency → persistent · 4 ✓ | — | — |
| parcel-106 · Find a shared failure and compare overall latency. | persistent+latency | regression+latency → latency+persistent · 5 ✓ | persistent+latency → persistent+latency · 4 ✓ | — | — |
| parcel-107 · Which error was repaired and are any checks unscored? | fixed+coverage | fixed+regression → coverage+fixed · 4 ✓ | fixed+regression → coverage+fixed · 4 ✓ | — | — |
| parcel-108 · Which check broke and what was the largest latency increase? | regression+latency | regression+latency → regression+latency · 6 ✓ | persistent+latency → latency+regression · 4 ✓ | — | — |
| parcel-109 · Contrast a regression with a passing example of the same rule. | counterexample | counterexample → counterexample · 7 ✓ | regression+coverage → regression+coverage · 4 × | — | — |
| parcel-110 · Separate an existing failure from a newly introduced one. | persistent+regression | regression+coverage → persistent+regression · 7 ✓ | regression+coverage → persistent+regression · 6 ✓ | — | — |
| campus-111 · Did every check receive a score? | coverage | coverage+latency → coverage+latency · 2 + | coverage → coverage · 1 ✓ | — | — |
| campus-112 · How much slower was the worst request? | latency | regression+latency → regression+latency · 3 + | latency → latency · 1 ✓ | — | — |
| campus-113 · Show a new failure. | regression | regression+coverage → regression+coverage · 2 + | regression → regression · 1 ✓ | — | — |
| campus-114 · What started working in the latest build? | fixed | fixed+regression → fixed+regression · 7 + | regression+coverage → regression+coverage · 4 × | — | — |
| campus-115 · Which failure carried over from the baseline? | persistent | persistent+regression → persistent+regression · 7 + | persistent → persistent · 4 ✓ | — | — |
| campus-116 · Which mistake survived the update and which request slowed down most? | persistent+latency | regression+latency → regression+latency · 5 × | persistent+latency → persistent+latency · 4 ✓ | — | — |
| campus-117 · Show a newly passing case and check for gaps. | fixed+coverage | counterexample+coverage → coverage+fixed · 4 ✓ | counterexample+coverage → coverage+fixed · 4 ✓ | — | — |
| campus-118 · Show a regression and compare response times. | regression+latency | regression+latency → regression+latency · 6 ✓ | regression+latency → regression+latency · 4 ✓ | — | — |
| campus-119 · Show a failure introduced by the update alongside a case that still works for that rule. | counterexample | counterexample+latency → counterexample+latency · 8 + | regression+coverage → regression+coverage · 4 × | counterexample → counterexample · 7 ✓ | regression → regression · 4 × |
| campus-120 · Show a persistent issue and a regression. | persistent+regression | persistent+regression → persistent+regression · 7 ✓ | persistent+regression → persistent+regression · 6 ✓ | — | — |
| venue-121 · How complete was the evaluation? | coverage | coverage+latency → coverage+latency · 2 + | coverage → coverage · 1 ✓ | fixed+regression → fixed+regression · 7 × | coverage → coverage · 1 ✓ |
| venue-122 · Show the largest jump in response time. | latency | latency → latency · 2 ✓ | latency → latency · 1 ✓ | latency → latency · 2 ✓ | latency → latency · 1 ✓ |
| venue-123 · What did the old build get right that the new build missed? | regression | counterexample+coverage → counterexample+coverage · 7 × | regression+coverage → regression+coverage · 4 + | regression → regression · 5 ✓ | regression → regression · 4 ✓ |
| venue-124 · Show one repair. | fixed | fixed+regression → fixed+regression · 7 + | fixed → fixed · 4 ✓ | fixed → fixed · 4 ✓ | persistent → persistent · 4 × |
| venue-125 · Show a persistent error. | persistent | persistent+regression → persistent+regression · 7 + | persistent → persistent · 4 ✓ | persistent → persistent · 4 ✓ | persistent → persistent · 4 ✓ |
| venue-126 · Show an error in both builds plus the biggest timing change. | persistent+latency | regression+latency → regression+latency · 6 × | persistent+latency → persistent+latency · 4 ✓ | regression+latency → regression+latency · 6 × | regression+latency → latency+persistent · 4 ✓ |
| venue-127 · What improved and did every test get graded? | fixed+coverage | fixed+coverage → fixed+coverage · 4 ✓ | coverage+latency → coverage+fixed · 4 ✓ | fixed+coverage → fixed+coverage · 4 ✓ | fixed+regression → coverage+fixed · 4 ✓ |
| venue-128 · Find a new issue and the biggest slowdown. | regression+latency | regression+latency → regression+latency · 6 ✓ | persistent+latency → latency+regression · 4 ✓ | regression+latency → regression+latency · 6 ✓ | regression+latency → regression+latency · 4 ✓ |
| venue-129 · Find a counterexample to a new failure. | counterexample | counterexample+coverage → counterexample+coverage · 7 + | counterexample → counterexample · 6 ✓ | counterexample → counterexample · 7 ✓ | counterexample → counterexample · 6 ✓ |
| venue-130 · Which mistake appeared only after the update and which affected both builds? | persistent+regression | regression+coverage → regression+coverage · 5 × | regression+coverage → regression+coverage · 4 × | persistent+regression → persistent+regression · 7 ✓ | persistent+regression → persistent+regression · 6 ✓ |

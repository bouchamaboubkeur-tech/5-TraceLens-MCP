# Phase 16.5 experiment design

## What changed

The [Phase 16 source](https://github.com/bouchamaboubkeur-tech/5-TraceLens-MCP/commit/90a8fe9051beb90ed5dc1d57f5733bcd687e1e44) offered 18 plans. The [updated investigator](../src/tracelens/lab/investigate.py) offers 20. It adds timing comparisons alongside persistent failures or fixes, explains the direction of pass/fail transitions and checks the scope of the model's proposed plan. When two explicit signals form a supported pair, the agent can restore a missing task. When one clear signal is present and the model adds a second goal without evidence of another request, the agent can trim it. Ambiguous wording may still lead to an incorrect plan.

The first verified MCP response includes each pair's outcome and both measured durations. It now supplies the regression list and timing citations directly. A detailed status claim still needs the requirement, scoped case and observed pair. Every tool result must match the validated run and its trace record. The attempt limit remains eight. A report revision selects the new replay path, preserving historical reports.

## Inputs and controls

The [dataset and runner](phase165.py) define 30 new questions over 127 paired routing examples. Each of three domains has ten questions, six single-goal and four two-goal. Fixture order rotates. The data include three all-pass projects, one explicit no-regression question with no matching regression, and seven projects with a simulated HTTP 503. Each project uses a single critical exact-match rule. The production runner, grader and decision policy process the fixtures. The 27 HOLD and three PASS decisions are shared by both models and do not count toward planner accuracy.

This is a development benchmark. The questions and labels were authored for this iteration before inference and were visible during development. The three domains reuse the same task families. The results describe these examples only. They do not measure free-form answer quality, scenario generation, multi-turn behavior, live target performance or generalization to arbitrary apps.

Qwen3 8B ran locally via Ollama. GPT-OSS 120B ran on Groq with low reasoning effort. Both received the same question, outcome counts, requirement ID, instructions and menu within each arm. Labels, fixture prompts, response text and decisions stayed outside the planner packet. Each provider made its own choice. The phase uses one sample per question per arm, temperature zero, alternating provider order where both are pending, and reversed question order after optimization. Provider throttling can separate the two calls in time. Retries are allowed only for unanswered requests and retain their input fingerprint.

## Scoring and replay

- **Raw exact** means the model chose the labeled goals before scope correction. **Exact** requires a complete investigation with precisely those goals. **Complete** allows extra goals. Goal order is immaterial. A counterexample is a separate diagnostic from a plain regression even if the answer contains a regression.
- **Required calls** come from the fixture labels. Every investigation needs the overview. A matched status needs a requirement and a case and observation for each cited pair. A comparison needs both pairs. Identical reads count once. Missing matches, coverage and timing need only the overview. The complete set across the 30 questions is 111 reads.
- **Excess calls** are attempts outside that set, including duplicates. **Missing reads** are reported separately because omitting an obligation can reduce calls. Even a plan with zero missing reads can miss a goal answerable from the overview. The matched subset compares only questions completed in both arms by the same provider.
- **Reuse only** replays the executed plans against a local MCP stub using the new read strategy. The audit checks that all findings are identical after stripping citation suffixes, then verifies each new citation. This isolates read savings from changed planning decisions.
- **Time** is wall time in milliseconds. Planner time includes the provider request. Investigation time includes planning and MCP reads, excluding server startup, rate-limit waits and offline verification. P95 uses nearest rank. Fixture request durations are synthetic. Token counts are provider-reported and may reflect prompt caching. Single runs, warm-up, network conditions and different tokenizers limit performance comparisons.

## Reproduce

From the repository root with the [environment installed](../README.md#run-it-live), replay the published records offline. The audit regenerates fixtures, compares packet fingerprints across providers, checks the recorded goals and replays every report. It regenerates the ledger and summary. It cannot independently attest that a provider produced a recorded response.

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m evaluation.phase165_audit
.\.venv\Scripts\python.exe -m pytest -q
```

For a new experiment use an empty output directory. Both commands default to local Qwen. To include hosted inference, supply your own GROQ_API_KEY through the process environment and append `--providers qwen groq` to each benchmark command. Leave credentials out of files and command history. Resume interrupted runs with the same arguments. Add `--retry` for unanswered requests after the provider's wait period. The source check normalizes line endings.

```powershell
New-Item -ItemType Directory -Force reports/repeat165
git archive --format=zip --output=reports/repeat165/base.zip 90a8fe9051beb90ed5dc1d57f5733bcd687e1e44 src
Expand-Archive reports/repeat165/base.zip -DestinationPath reports/repeat165/base
$env:PYTHONPATH = "reports/repeat165/base/src"
.\.venv\Scripts\python.exe -m evaluation.phase165 before --out reports/repeat165
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m evaluation.phase165 after --out reports/repeat165
```

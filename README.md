# TraceLens MCP

**Compare two versions of an AI application before you ship.** TraceLens tests your endpoints with the same prompts, checks both answers against your requirements and investigates regressions through two read-only MCP servers. Run locally with deterministic rules or add Qwen3 8B for test generation and investigation planning.

## Install and try it

In a Python 3.12 virtual environment, run these two commands. The demo needs no API key or model.

```sh
python -m pip install https://github.com/bouchamaboubkeur-tech/5-TraceLens-MCP/archive/refs/heads/main.zip
tracelens demo --view
```

**[Set up Windows or Linux and connect your app](GETTING_STARTED.md)** | [Installation tests](https://github.com/bouchamaboubkeur-tech/5-TraceLens-MCP/actions/workflows/install.yml)

## Explore the dashboard

![TraceLens dashboard with paired results, five regressions and six MCP evidence calls](portfolio/dashboard.png)

Click **Regressions** to filter changed checks. Open a row to compare prompts, expected values and actual answers. Follow an evidence ID into **MCP trace** to inspect the tool arguments and verified response behind each finding.

```sh
tracelens view
```

This opens the latest saved evaluation in your browser. The dashboard works offline and never contacts the target applications. [Open several runs or save a dashboard](GETTING_STARTED.md#review-a-saved-run-in-the-dashboard) · [See the MCP trace](portfolio/mcp-trace.png) · [See the response comparison](portfolio/comparison.png)

[Watch the walkthrough](portfolio/TraceLens-CLI.mp4?raw=true) | [Demo evidence and commands](portfolio/README.md)

The sample candidate recommends a $650 laptop under a $500 cap. Five of six paired checks regress, so TraceLens recommends **HOLD**. Run `tracelens demo --missing` to see why an unavailable candidate yields **INSUFFICIENT EVIDENCE**.

## Connect your own endpoints

Replace the URLs with your authorized staging endpoints. This example sends a JSON question and reads the answer field. Edit the generated file to match your app, then check the call estimate before running the final command.

```sh
tracelens init --connector message --base http://127.0.0.1:8000/old --candidate http://127.0.0.1:8000/new --prompt "French for hello?" --expected bonjour
tracelens evaluate tracelens.json --rules-only --dry-run
tracelens evaluate tracelens.json --rules-only
```

Omit `--rules-only` with local Ollama and `qwen3:8b` installed to generate variations and plan the investigation. The [guide](GETTING_STARTED.md) covers chat completions, authentication, offline recordings, privacy and troubleshooting.

![Application evaluation architecture](portfolio/application.png)

[Editable architecture](portfolio/application.svg) | [CLI implementation](src/tracelens/lab) | [Automated installation test](scripts/installation_smoke.py)

## Run the repository examples

[Run an autonomous evaluation](examples/lab/AUTONOMOUS.md) against two authorized JSON endpoints. TraceLens generates a shared test suite, executes both versions, grades each pair and investigates the results through two scoped MCP servers. The final brief cites verified observations and records what remains unknown.

With [dependencies installed](#run-it-live) and Qwen3 8B running in Ollama, try two versions of a support routing prompt.

```powershell
.\evaluate.cmd evaluate examples/lab/ollama.json --follow-up
```

[Connect a custom application](examples/lab/README.md#connect-your-application) · [Try a no-model demo](examples/lab/AUTONOMOUS.md#no-model-shopping-demo)

In a recorded Qwen3 8B test, both versions passed the two original routing examples. A generated variation exposed a duplicate-payment routing error in the candidate. After [installing dependencies](#run-it-live), replay the four paired checks offline.

```powershell
.\evaluate.cmd score examples/lab/ollama.json examples/lab/recording/suite.json examples/lab/recording/manifest.json
```

[Autonomous evaluation roadmap](AUTONOMOUS_UPGRADE_PLAN.md) · [Frozen cases](examples/lab/recording/suite.json) · [Observed answers](examples/lab/recording/manifest.json)

The original Synapse demo below uses a separate seven-tool catalog. The application evaluator discovers five run-specific tools and supports offline decision replay.

## Investigation efficiency · Phase 16.5

On 30 new questions, Qwen3 8B answered exactly the requested diagnostics in **25/30** investigations, up from **13/30**. Total MCP calls fell from 155 to 105. Complete answers stayed at 26/30. Groq rate limits left 11 paired GPT-OSS trials. Exact answers held at 9/11 while calls fell from 59 to 42.

[Comparison and limitations](evaluation/PHASE165.md) · [Question-by-question results](evaluation/phase165_results/CASES.md) · [Replay instructions](evaluation/PHASE165_METHOD.md)

## Reserved comparison · Phase 16

On 30 reserved synthetic cases, optimized Qwen3 8B and GPT-OSS 120B each gathered all requested evidence in **24/30** investigations. GPT-OSS chose exactly the requested goals in 24, compared with Qwen’s 17. Both missed all three questions combining a persistent failure with a timing comparison. The deterministic release policy made 30/30 correct decisions on these same inputs.

[Detailed before-and-after comparison](evaluation/PHASE16.md) · [Every question and plan](evaluation/phase16_results/CASES.md) · [Reproduce the audit](evaluation/PHASE16_METHOD.md)

## Agent reliability · Phase 15

The optimized local workflow detected **15/15 seeded defect trials**, up from **12/15**. It gathered the requested evidence in 27/27 development trials, up from 3/27. The benchmark deliberately stresses two-part requests and includes repeated cases. On 12 separate indirect questions, exact plan selection fell from 6 to 5 as the agent sometimes requested extra checks.

[Read the comparison, costs and limitations](evaluation/PHASE15.md) · [Inspect the measured results](evaluation/phase15_results/summary.json)

## Would you ship v3?

[![Watch the 60-second TraceLens demo](portfolio/TraceLens-Cover.jpg)](portfolio/TraceLens-Demo.mp4)

[Watch or download the MP4](portfolio/TraceLens-Demo.mp4?raw=true) · [Chapter guide](portfolio/README.md) · [Recorded MCP evidence](portfolio/session.json) · [Evaluation](evaluation/PHASE75.md)

Synapse v3 scored **1.00 on both entity and relationship F1**, just like v2. Yet the number of turns with correct claim states dropped from **10/12 to 8/12**. The graph captured the right amount, €350, but classified the budget as a fact instead of a constraint.

The video is a silent, edited replay of three local investigations. Each starts with the same calls to list runs, compare metrics and locate changed failures. Watch how the question changes the next tool calls.

| Question or condition | Qwen’s plan | What the host verified |
|---|---|---|
| Did the same new error occur twice in succession? | `new+next` | Runs and Specs disagree on the budget category at Nova turns 5 and 6. Evidence E4–E7 establishes repetition. The cause remains open. |
| How did the slowest requests compare? | `timing` | Two calls to `slowest_turn` show a 15.72 ms increase in peak visible latency. The peaks came from different requests, so a direct slowdown remains unproven. |
| Repeat the first question with `expected_state` hidden after discovery | `new+next` | The host still recommends **hold** based on two new failures. It marks the report partial and omits the category comparison. |

**Replay all three in a terminal** with Python 3.12 from the repository root. This reads the bundled recording and needs no packages, model or credentials.

```powershell
python -X utf8 scripts/demo.py
```

## Architecture

![The Python host asks Qwen for a plan, queries Runs and Specs over separate MCP stdio sessions, then verifies evidence and writes a decision, brief and trace.](portfolio/architecture.png)

[Editable diagram](portfolio/architecture.svg) · [MCP host](src/tracelens/host.py) · [Planner](src/tracelens/agent.py) · [Verifier](src/tracelens/verify.py)

1. **Discover capabilities.** The host starts two local server processes, checks tool schemas and reads the metric definitions from `spec://metrics/replay`.
2. **Choose evidence.** Given the user’s question and initial observations, Qwen selects one or two goals from a constrained menu. For example, it can pair a new failure with a persistent one or request a timing comparison. Without a question, the host uses a fixed checklist.
3. **Execute the plan.** Python binds run, case and turn identifiers to the selected tools. The investigation has a budget of eight tool attempts including retries. The default agent allows one correction for a malformed choice.
4. **Verify and decide.** The verifier reconstructs findings from trace records. New failures or incomplete candidate coverage trigger a hold. Missing versions or incompatible fixtures yield insufficient evidence. A pass applies only to the selected comparison.

| MCP server | Responsibility | Discovered tools |
|---|---|---|
| [Runs](src/tracelens/runs.py) | Report what happened | `list_runs`, `compare_runs`, `list_changes`, `inspect_turn`, `slowest_turn` |
| [Specs](src/tracelens/specs.py) | Define expected claim states | `expected_state`, `find_cases` |

## Does better planning improve the investigation?

We scored whether the agent collected **every observation the question required**. The release policy made the correct decision on all 24 questions with both planners, so decision accuracy alone would have hidden the difference.

| Model | Complete before | Complete after | Exact evidence scope after |
|---|---:|---:|---:|
| Qwen3 8B · Ollama | 11/24 | **22/24 (91.7%)** | 20/24 |
| GPT-OSS 120B · Groq | 13/24 | **23/24 (95.8%)** | 23/24 |

Both models went from **0/4 to 4/4** on questions requiring two claim changes. Exact scope also penalizes unnecessary evidence. Qwen used 151 tool attempts after optimization, up from 135.

These 96 trials used 24 fresh synthetic questions over six related snapshots. The expanded planner could express all 24 investigations, up from 16. The gain measures the whole agent design. One unanswered Groq baseline request was retried with identical input, bringing its first-attempt score of 12/24 to 13/24.

[Full comparison](evaluation/PHASE75.md) · [Every question and action](evaluation/phase75_results/QUESTIONS.md) · [Reproduction method](evaluation/PHASE75_METHOD.md) · [Earlier 30-case evaluation](evaluation/PHASE7.md) · [Rules-only control](evaluation/RESULTS.md)

## Run it live

Use PowerShell on Windows with Python 3.12 and Ollama running. The demo starts both MCP servers automatically. Groq is used only in evaluation.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
ollama pull qwen3:8b
.\.venv\Scripts\python.exe -X utf8 scripts/demo.py --live
```

Ask your own question or run the offline checklist without Ollama.

```powershell
.\run.cmd v2 v3 --ask "Show the new failure alongside the one that also existed before."
.\run.cmd v2 v3
.\run.cmd v3 v4
.\run.cmd v2
```

The three checklist examples return **hold**, **pass** and **insufficient evidence**, respectively. Add `--mode burst` or `--mode isolated` to change suites. Each `run.cmd` investigation writes `brief.md`, `decision.json` and `trace.jsonl` under `reports/`.

[Read a compound investigation](evaluation/demo/compound/brief.md) · [Inspect consecutive failures](evaluation/demo/continuity/brief.md) · [Compare peak latency](evaluation/demo/peaks/brief.md)

<details>
<summary>Inspect the MCP servers and run the tests</summary>

With Node.js installed, query each server directly using the MCP Inspector CLI.

```powershell
npx -y @modelcontextprotocol/inspector --cli .venv/Scripts/python.exe src/tracelens/runs.py --method tools/list
npx -y @modelcontextprotocol/inspector --cli .venv/Scripts/python.exe src/tracelens/specs.py --method resources/list
```

Print the evidence behind a saved report, run the tests and check formatting.

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/replay.py evaluation/demo/continuity
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check src tests evaluation scripts
.\.venv\Scripts\ruff.exe format --check src tests evaluation scripts
```

</details>

## Scope and limitations

The [importer](scripts/import_synapse.py) checks the fixture digest and selects measurement fields from synthetic Synapse Phase 10 reports v2–v4. The bundled examples cover four conversations. The original reports omit the scorer revision. The two servers share an OS account, so process separation alone provides no security boundary.

[Build plan through Phase 8](PROJECT_PLAN.md) · [Demo tests](tests/test_demo.py) · [Integration tests](tests/test_tracelens.py)

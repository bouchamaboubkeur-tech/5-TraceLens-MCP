# Test two versions of your AI app

TraceLens sends the same inputs to two JSON endpoints you authorize. You supply examples and a trusted rule for what should happen. TraceLens grades the answers and investigates failures using two read-only MCP servers. Start with synthetic prompts and staging endpoints.

## 1. Install

Use Python 3.12 with pip. Open a terminal in an empty working directory. Pick your platform.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux or macOS**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

Then run these commands on either platform. The ZIP installs the current GitHub version without Git. From a cloned repository you can use `python -m pip install .` instead.

```sh
python -m pip install https://github.com/bouchamaboubkeur-tech/5-TraceLens-MCP/archive/refs/heads/main.zip
tracelens --version
tracelens demo
```

The demo starts two synthetic shopping APIs on a temporary loopback port and stops them after the run. No model or key is needed. Six paired checks include a $500 budget and a follow-up. Five regressions trigger **HOLD**. Look for P1 and P2 in the brief. The $650 suggestion already exceeded the explicitly stated budget before the $700 follow-up. The evidence cannot establish the cause. The demo also verifies the saved decision offline.

Try `tracelens demo --missing`. The candidate returns HTTP 503. With zero verified pairs, expect **INSUFFICIENT EVIDENCE**. A **PASS** means the configured checks and thresholds were met for the tested inputs. Always read the brief. A completed command can report any of these decisions.

## 2. Connect your application

Choose **one** starter. Both create `tracelens.json` in the current folder without making requests. Use `--out another.json` to keep multiple projects.

### Chat completions

```sh
tracelens init --base https://staging.example.org/v1/chat/completions --candidate https://preview.example.org/v1/chat/completions --model your-model --token-env APP_TOKEN
```

Replace the example URLs and model. This sends a `messages` array of role/content objects and reads `choices.0.message.content`. Set APP_TOKEN using your environment or secret manager. The variable name goes in the file. The value becomes a bearer header on **both** requests. Only use a shared token for endpoints you trust with that token. Edit each target's `token_env` for separate credentials or omit it for unauthenticated apps. Change each target's `model` or `system` to compare two prompts or models on one endpoint.

For a complete local practice run, start `tracelens serve` in another activated terminal. Run `tracelens init` without flags to use its two chat endpoints. Continue to step 3. Stop the server with Ctrl+C afterward.

### Plain JSON

```sh
tracelens init --connector message --base http://127.0.0.1:8000/old --candidate http://127.0.0.1:8000/new --prompt "French for hello?" --expected bonjour
```

The request is `{"question":"French for hello?"}`. The response should look like `{"answer":"bonjour"}`. For `{"result":{"text":"bonjour"}}`, set both `response` fields to `result.text`. Change `request` for another input field. History mode sends previous turns. Single-message mode requires a `session` field for multi-turn tests. Only loopback URLs may use HTTP or `local: true`. Remote URLs require HTTPS. No redirects, URL credentials, query strings, streaming or browser interfaces. Use a small adapter for other formats. See [field mappings](examples/lab/README.md#connect-your-application).

### Define trusted checks

Edit `purpose`, `rules` and `cases`. The default project tests a duplicate charge that must route to billing. Replace it for your domain. Every turn names its rule IDs. Give each rule a source you can review. Start with at least one known-good input per rule.

| Desired behavior | Fields to use inside a rule |
|---|---|
| Return exactly one label | `"kind":"exact","expected":"billing"` |
| Allow either translation | `"kind":"member","expected":["bonjour","salut"]` |
| Accept a rounded measurement | `"kind":"numeric","expected":10,"tolerance":0.1` |
| Require a JSON object with an ID | `"kind":"schema","expected":{"type":"object","required":["id"]}` |

Exact text is case-sensitive. Mark critical requirements with `"severity":"critical"`. Free-form rubric votes are advisory. Review generated variants to make sure they preserve the original intent.

## 3. Preview, run and investigate

```sh
tracelens evaluate tracelens.json --rules-only --dry-run
tracelens evaluate tracelens.json --rules-only
```

The first command estimates usage without contacting either target. The second sends real requests using your configured cases and deterministic checks. It prints a folder like `reports/abc123`. Use the actual path below.

```sh
tracelens ask reports/abc123 "Which new failures appeared?" --rules-only
tracelens ask reports/abc123 "Check coverage and latency" --rules-only
tracelens replay reports/abc123
```

Ask uses saved observations and MCP tools. Replay rechecks integrity, citations and the decision offline. Neither command calls your app. Keep the run folder intact.

### Add local AI

With Ollama running locally, install the model once. The following commands request two new variations, save the suite for review and then evaluate both versions using the same reviewed file.

```sh
ollama pull qwen3:8b
tracelens plan tracelens.json --generate 2 --out suite.json
tracelens evaluate tracelens.json --suite suite.json --dry-run
tracelens evaluate tracelens.json --suite suite.json
```

Inspect the prompts and generation summary before execution. Without `--rules-only`, local Qwen can plan investigations. For a single autonomous command use `tracelens evaluate tracelens.json`. Planning may contact Ollama even during a dry run. Groq is unnecessary. See [retests, budgets and recovery](examples/lab/AUTONOMOUS.md).

## Review a saved run in the dashboard

Run `tracelens demo --view` to start the sample applications, evaluate them and open the results. After an evaluation of your own app, use `tracelens view` from the same directory. With no arguments this selects the most recently modified `reports/*/index.json`. To choose a different report, replace the example paths below with the folders printed by TraceLens.

| Command | Result |
|---|---|
| `tracelens view reports/abc123` | Open one verified run in your browser |
| `tracelens view reports/abc123 reports/xyz456` | Switch between two independent runs using the top menu |
| `tracelens view reports/abc123 --out dashboard.html` | Create a standalone file without launching a browser |

The viewer checks each run with the same offline replay used by the CLI. It never contacts your apps, an LLM or an MCP server. If replay fails, the viewer stops. Check that the selected folder contains the original sealed evaluation, including `index.json`. Older formats may be incompatible. The viewer cannot open an isolated recording template.

1. **Overview** shows your release decision and paired checks. A single case can have multiple checks across turns, rules and repeats. Pass rates use scored pairs. Median timings use matched required requests. Select **Decision details** for policy thresholds, blockers and gaps.
2. **Test results** filters by outcome or generated cases. Search case names, pair IDs, prompts or rule IDs. Select a row to compare the expected value, both responses and the grading reasons. A regression means the baseline passed and the candidate failed.
3. **MCP trace** shows the recorded plan and the sequence of calls to Runs and Specs. Select a citation such as E3 to inspect its arguments and recorded result. Missing calls and partial investigations remain visible. A local rules plan uses the same evidence tools as a model-selected plan.
4. **Export brief** downloads the selected run's Markdown brief. Review it before sharing.

The viewer writes a static HTML snapshot to `reports/views` unless you specify `--out`. Keep it private. It contains prompts, extracted answers and tool evidence for every selected run. Delete snapshots separately when removing the original recordings. Regenerate the dashboard to recheck the original evidence. Use a JavaScript-enabled browser and open the printed file manually if the browser does not launch.

## 4. Already have answers?

Create a blank recording for the exact configuration and suite. Use a new filename if one already exists.

```sh
tracelens plan tracelens.json --out offline-suite.json
tracelens template tracelens.json offline-suite.json --out recording.json
```

For each observation, keep the generated IDs, case, turn, repeat and target. Set `error` to null, `answer` to the extracted value and `ms` to the measured duration. For a failed request leave the answer null, set an error label and remove later turns for that target, case and repeat. Missing observations remain gaps. This is offline scoring of imported answers. Full decision replay requires an intact evaluation folder.

```sh
tracelens score tracelens.json offline-suite.json recording.json
```

## Usage and privacy

One single-turn case costs two target calls per repeat. Three single-turn cases with two repeats cost 12. Retries and optional follow-ups can add calls. Configure `max_calls`, `max_cost` and each target's `cost_per_call` together. The default zero cost is an unset estimate. Check your provider's actual pricing. Local generation and judging are separate from target estimates.

Run folders contain project details, prompts, extracted answers, timings, evidence and decisions. Questions are saved under `reports/questions`. Files stay on disk until you remove them. Delete the relevant run folder, matching question files and any exported suites, recordings or backups to remove local copies. Remote targets have independent retention policies. Keep these files outside source control. Review even the brief for private labels and identifiers before sharing. Publish synthetic examples whenever possible.

## Troubleshooting

| Symptom | Next step |
|---|---|
| Python or activation unavailable | Use your Python 3.12 executable. On Windows replace `py -3.12` with `python` if appropriate. If activation is blocked, run `.venv\Scripts\python.exe -m pip` and `.venv\Scripts\tracelens.exe` directly. |
| Command missing | Activate the same environment and run `python -m pip show tracelens-mcp`. |
| Existing file | Choose a fresh `--out` path. TraceLens refuses to overwrite a starter. |
| Connection or field errors | Run `tracelens check tracelens.json` for an unauthenticated HEAD check. A 405 can still mean POST works. Check credentials, JSON paths and the saved observation errors. |
| No generated cases | Inspect the generation summary and `ollama list`. Use `--rules-only` for a deterministic first run. |
| Incompatible suite | Regenerate the suite after changing rules or inputs. Keep each recording with its original suite. |
| Integrity check failed | Restore the original folder. Avoid editing signed-off evidence to change the decision. |

# Test two versions of an AI application

TraceLens now generates test conversations, sends the same user turns to two HTTP applications and compares their answers against developer-supplied requirements. Use the [autonomous workflow](AUTONOMOUS.md) for a single command with MCP investigation and a release decision. This guide also covers the individual steps. The existing Synapse investigator remains available through `run.cmd`.

## Start with a real result

We ran two [prompt versions](ollama.json) on local Qwen3 8B. The candidate deliberately changes the routing instruction for duplicate payments. Both versions passed the two hand-written cases. A generated question exposed a difference.

| Message | Origin | V1 | V2 | Required |
|---|---|---|---|---|
| I was charged twice for one order. | Seed | billing | billing | billing |
| I got charged twice for the same order. Which team handles this? | Qwen variation | billing | **access** | billing |
| I need to reset my password. | Seed | access | access | access |
| I forgot my password and need to change it. Can you help me with that? | Qwen variation | access | access | access |

This is one synthetic run, with **4/4 versus 3/4** exact matches. Both targets use the same underlying model. The small example illustrates why phrasing matters. It cannot establish general accuracy or explain the model's internal cause.

After installing [the locked dependencies](../../README.md#run-it-live), run these commands from the repository root in PowerShell. This first command reads the [frozen suite](recording/suite.json) and [recorded answers](recording/manifest.json) offline.

```powershell
.\evaluate.cmd score examples/lab/ollama.json examples/lab/recording/suite.json examples/lab/recording/manifest.json
```

For a live comparison, start Ollama with `qwen3:8b` installed. Reuse the frozen questions or generate a new set.

```powershell
.\evaluate.cmd run examples/lab/ollama.json examples/lab/recording/suite.json
.\evaluate.cmd plan examples/lab/ollama.json --generate 2 --out reports/routing.json
.\evaluate.cmd run examples/lab/ollama.json reports/routing.json --dry-run
.\evaluate.cmd run examples/lab/ollama.json reports/routing.json
```

Live answers and generated scenarios can vary. Choose fresh paths for `--out`. TraceLens refuses to overwrite a file. On other platforms use `PYTHONPATH=src python -m tracelens.lab` in the project virtual environment in place of `.\evaluate.cmd`.

## Try the no-model local demos

In terminal one, start the two synthetic applications on loopback. Stop them with Ctrl+C.

```powershell
.\evaluate.cmd serve
```

In terminal two, check connectivity, prepare the shopping cases and run both versions.

```powershell
.\evaluate.cmd check examples/lab/shopping.json
.\evaluate.cmd plan examples/lab/shopping.json --out reports/shop.json
.\evaluate.cmd run examples/lab/shopping.json reports/shop.json
.\evaluate.cmd plan examples/lab/support.json --out reports/support.json
.\evaluate.cmd run examples/lab/support.json reports/support.json
```

The [shopping sample](shopping.json) uses a custom response mapping and a catalog. Its initial three-turn conversation tests a $500 limit, an implicit follow-up and a change to $700. The boundary generator adds independent $499, $500 and $501 cases. Expect five new failures and one stable pass. The [support sample](support.json) uses a chat-completions shape and exact labels. Expect one new failure and one stable pass. Demo endpoints use deterministic logic and simulated usage. Add `--generate 2` to a plan command to test additional Qwen variations.

For the original data, `.\evaluate.cmd synapse v2 v3` maps the bundled replay snapshots into the same paired outcome format. It retains the recorded active-claim checks and graph metrics.

## Connect your application

1. Copy a sample configuration to a local folder under `reports/`. Supply two distinct version IDs and the exact authorized test endpoints. Use sandbox accounts with no real purchases, messages or other external effects. Review configurations before running them.
2. Define a purpose and trusted rules. Add labeled example conversations if available. The order of `targets` sets baseline then candidate.
3. Generate a suite, inspect its messages and coverage, then use `--dry-run` before issuing POST requests. To change a frozen suite, edit the source project and generate a new one.
4. Read `reports/<run-id>/scores.json` for paired grades and reasons. Use the adjacent `manifest.json` for individual attempts and `suite.json` for inputs. Retain the original project for replay. Use `score CONFIG SUITE MANIFEST --out reports/regraded.json` to compare again without contacting targets.

### Target mapping

| Configuration | Meaning |
|---|---|
| `id`, `url` | Unique version and exact POST URL. HTTPS for remote targets. Explicit `local: true` for localhost or loopback. No redirects, URL credentials, query strings or fragments. |
| `request`, `input_mode` | Top-level JSON key and input form. Default `messages` and `history` send role/content messages. Use `message` to send just the current text. |
| `response`, `usage` | Dot paths for the returned answer and optional total tokens. Default answer path is `choices.0.message.content`. An empty response path selects the whole JSON body. |
| `session` | Optional top-level request key for an isolated client-generated ID. Required for multi-turn message mode. History mode sends each version its own previous responses. |
| `model`, `system` | Optional model and history-mode system message for prompt comparisons. |
| `token_env` | Name of a local environment variable for bearer authentication. Keep the actual value outside the config. |
| `cost_per_call`, `retry_safe` | Configure a conservative cost upper bound per request. Enable retries only for safe repeatable operations. |

The runner handles JSON over HTTP. Streaming, server-issued session handshakes, browser automation and arbitrary request templates need adapters. A HEAD check reports reachability only. HTTP 405 can mean the server supports POST alone.

### Designing tests

- **From a written spec** — `.\evaluate.cmd draft reports/requirements.txt --out reports/draft.json` asks local Qwen for testable requirements with verbatim source quotes. Review the suggestions. Copy selected items from `proposals` to `rules` in a project. They start as `explore` and stay unscored until you define a trusted check.
- **From rules alone** — omit `cases` and request at least one generation per rule. The generator prioritizes uncovered critical rules, then other uncovered rules and seed variations. Catalog checks need a seed with a numeric limit. Describe when the expected answer applies.
- **From examples** — link every turn to one or more rule IDs. Use `anchors` for literal strings that must survive rewriting. The generator preserves per-turn numbers and the existing scoring conditions, normalizes common strict budget phrasing to inclusive wording and runs a separate fidelity check with the same model. It rejects duplicate conversations and retries up to three proposals per requested case. Review generated messages because model-based checks can miss semantic changes.
- **Limits** — `--generate` requests 0–20 additional conversations. Inspect `accepted`, `rejected`, `uncovered` and per-rule turn counts. The same saved inputs are used on both versions. Generation settings and a digest travel with the suite.

### Grading and evidence

Every rule needs an ID, a source, a description and a kind. Optionally add a dot-path `field`, plus `severity` of `normal` or `critical`.

| Kind | How to define correctness |
|---|---|
| `exact` | Supply an exact JSON value in `expected`. Text matches are case-sensitive. |
| `numeric` | Supply an expected number and absolute `tolerance`. |
| `member` | Supply a nonempty array of allowed answers. |
| `schema` | Supply an inline JSON Schema. External references are unsupported. |
| `catalog` | Supply an ID-to-price map in the project, matching currency and a turn `limit` inherited until changed. Every returned ID must exist and be affordable. Empty lists fail. |
| `rubric` | Put criteria in the description and use `--judge` on run or score. Local Qwen evaluates anonymous answers twice in opposite orders. Only consistent labels with supporting quotes become advisory findings. All rubric grades stay in review or unscored. |
| `explore` | Collect examples without asserting correctness. |

Each pair represents one case, repetition, turn and rule. New failures, fixes, persistent failures and stable passes form the scored denominator. Errors, reviews and unscored evidence remain separate. Reports include attempt counts, usage when reported and median successful request latency. The evaluator preserves the response field for auditing. It cannot verify that an external service is actually running the version declared in its config.

### Run limits and privacy

Project defaults are one repetition, 60 application attempts, 15 seconds per HTTP timeout, sequential execution, no retries and zero configured cost. Set `repeats`, `max_calls`, `timeout`, `retries` and `max_cost` as needed. Budgets cover application calls including failed attempts. Qwen generation and optional judging run separately on localhost. A zero cost estimate assumes free targets. The runner cannot enforce a provider invoice. It stops a failed conversation and records missing checks separately.

Use synthetic inputs. Local recordings contain prompts and answers. The runner discards detected credential echoes, but arbitrary personal data may remain. Keep recordings private and inspect them before sharing. Only use trusted configurations and source files. Keep third-party secrets out of prompts and use environment variables for authentication.

[Upgrade roadmap](../../AUTONOMOUS_UPGRADE_PLAN.md) · [Implementation](../../src/tracelens/lab) · [Tests](../../tests/test_lab.py)

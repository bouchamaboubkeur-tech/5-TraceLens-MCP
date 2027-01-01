# Application evaluation in 49 seconds

[Play the silent CLI walkthrough](TraceLens-CLI.mp4?raw=true) | [Installation guide](../GETTING_STARTED.md) | [Architecture](application.svg)

This edited walkthrough uses two verified runs of the installed CLI. Both use the local rules planner with real HTTP requests to synthetic applications and two MCP stdio servers. The displayed replay path uses RUN_ID as a placeholder.

| Time | Recorded findings |
|---|---|
| 00:00 | `tracelens demo` starts two local applications. |
| 00:07 | P1 compares $500 with $650 under an explicit $500 cap. |
| 00:14 | P2 compares $480 with $700 under the inherited cap. |
| 00:21 | E1 provides paired outcomes, E2 provides the rule, E3 and E5 verify observations, and E4 and E6 verify the case context. |
| 00:28 | Five of six paired checks regress. Offline replay verifies HOLD. |
| 00:35 | `tracelens demo --missing` returns INSUFFICIENT EVIDENCE after HTTP 503 responses. |
| 00:42 | Use `tracelens init --help` to start your own project. |

Reproduce the evidence with the two demo commands. Compare the printed brief with `investigation.json` in each run folder. Run IDs and measured timings vary.

# TraceLens in 60 seconds

[Play the silent demo](TraceLens-Demo.mp4?raw=true) · [Inspect all three traces](session.json) · [Run locally](../README.md#run-it-live)

The animation condenses a local Qwen3 8B session with two MCP servers. The clock follows the edit. For measured latency, see the [evaluation](../evaluation/PHASE75.md).

| Time | What happens |
|---|---|
| 00:00 | TraceLens investigates a proposed release of Synapse v3 against v2. |
| 00:04 | Entity and relationship F1 stay at 1.00. Correct claim states fall from 10/12 to 8/12. |
| 00:10 | The Python host discovers five tools on Runs and two on Specs. Each server communicates through its own MCP stdio session. |
| 00:16 | After three initial calls, Qwen selects `new+next` to investigate consecutive failures. |
| 00:23 | Runs reports a €350 budget as a fact. Specs expects a constraint. Evidence pairs E4–E5 and E6–E7 show the mismatch on Nova turns 5 and 6. |
| 00:33 | A latency question leads to `timing`. The peak rises from 1,466.03 ms to 1,481.75 ms, but the requests differ. |
| 00:41 | The demo removes `expected_state` from the host catalog after discovery. Two new failures still justify a hold. The missing tool prevents verification of the category mismatch. |
| 00:48 | On a separate 24-question evaluation, complete answers rise from 11 to 22 for Qwen and 13 to 23 for GPT-OSS. |
| 00:56 | Closing credits. |

## Inspect the recording

From the repository root, run `python -X utf8 scripts/demo.py` to print the questions, selections, calls and findings. Evidence IDs restart at E1 for each question.

After [setup](../README.md#run-it-live), capture a new session with the following command. Choose an unused filename. Live model selections can vary.

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/demo.py --live --save my-session.json
```

[Demo source](../scripts/demo.py) · [Evidence verification tests](../tests/test_demo.py) · [Architecture](architecture.svg)

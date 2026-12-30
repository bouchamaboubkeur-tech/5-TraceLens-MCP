# TraceLens 0.6 · Development evaluation

**The main development set was too easy to establish whether Qwen mattered.** The final candidate and a model-free control both passed 30/30. Given twelve different questions about the *same* observations, the candidate found all requested evidence on 10/12 questions. The control did so on 5/12. That second result is the strongest reason to retain the local planner for open-ended questions. A fixed workflow remains sufficient for the narrow checks it covers.

[Question probe](contrast.py) · [Per-question outcomes](results/contrast.jsonl) · [Development results](results/candidate.jsonl) · [Actual MCP replay](demo/continuity/brief.md)

## Controlled comparisons

Each row used the same 30 development cases once. Timings include the host loop and any local model requests. The synthetic harness replaces stdio with in-memory tool responses. The figures exclude server startup, transport and model warm-up. These are development measurements on one machine. Token counts combine prompt and generated tokens, including zero on short-circuit cases.

| Approach | Tasks passed | Median / p95 ms | Median tokens | Mean tool attempts |
|---|---:|---:|---:|---:|
| [A · Fixed new-failure checklist](results/checklist.jsonl) | 16/30 | 0.2 / 0.6 | 0 | 3.80 |
| [B · Single Qwen decision on a fixed packet](results/single.jsonl) | 22/30 | 340 / 393 | 321.5 | 5.17 |
| [C1 · Full action menu](results/full.jsonl) | 25/30 | 334 / 592 | 282 | 4.57 |
| [C2 · Filter unavailable actions](results/filtered.jsonl) | 25/30 | 424 / 574 | 357 | 4.57 |
| [C3 · Compact observations](results/compact.jsonl) | 25/30 | 383 / 548 | 256.5 | 4.57 |
| [C4 · Adaptive stopping](results/adaptive.jsonl) | 25/30 | 257 / 295 | 145 | 4.63 |
| [C5 · Candidate with evidence coverage checks](results/candidate.jsonl) | 30/30 | 237 / 288 | 145 | 4.70 |
| [Control · First available action plus C5 rules](results/rules.jsonl) | 30/30 | 0.3 / 0.8 | 0 | 4.70 |

- Filtering alone changed which cases failed and increased median time. It still prevents selecting unavailable diagnostics. Compact summaries reduced the raw evidence sent to the model. Skipping unnecessary follow-ups had the largest latency benefit.
- C4 missed two repeated discrepancies, a timing request and two mixed questions. C5 checks for explicit measurement requests and inspects a second adjacent failed turn in the same conversation. It distinguishes continuity across turns from a failure shared across versions. C5 gained five cases and lost none against C4. Changes in C5 are a bundle, so their individual effects are unknown.
- The candidate attempted at most seven reads, recorded no unsafe passes among **19** hold or insufficient-evidence tasks and handled all five injected faults. In seven cases the deterministic checks or failures ended the investigation before inference. Four of the 23 initial Qwen choices were changed by the coverage checks. The JSONL records both choices.
- The rules control selects the first available group, then uses the same coverage logic. It is intentionally stronger than the original checklist. Its tie shows that the 30-case result alone cannot measure semantic routing.

## Same evidence, different questions

The extra probe reuses a development comparison with one added issue and one resolved issue. Only the question and grading requirement change. Each group has three paraphrases.

| Evidence requested | Rules | Candidate |
|---|---:|---:|
| Newly introduced issue | 3/3 | 3/3 |
| Resolved issue | 0/3 | 2/3 |
| Timing | 0/3 | 3/3 |
| New issue and timing | 2/3 | 2/3 |

The candidate gained five questions, lost none and tied on seven. It interpreted “What recovery did we gain over the previous release?” as a new failure and timing question. It also missed the timing part of “Which assertion broke and did either run keep the user waiting longer?” Both misses are preserved. These are related probes of one scenario, not twelve independent release incidents.

## Verification and faults

The host computes the decision from measured counts, comparability and issue changes. Qwen chooses diagnostics through an enumerated action schema. Generated prose cannot add report facts. Evidence IDs, tool arguments, data values and claim categories are checked by reconstructing scoped findings. In the actual Synapse replay the €350 budget was active in both records. Its category was fact where the specification required constraint. Matching differences on successive turns do not prove a shared cause.

The offline [verifier ablation](ablate.py) retained 216/216 recorded findings. It rejected 432/432 deliberately altered copies using fabricated citations or appended causal claims. A bypass would publish every altered copy. This measures exact-match enforcement against injected mutations. It is not an estimate of model hallucination frequency or independent validation of the compiler itself.

Timeouts and connection errors receive one retry per failed read within the total budget. A lost Specs lookup leaves the independently supported hold intact and removes the unresolved explanation. A missing comparison prevents approval. The tests cover loss of a tool after discovery. A failure to launch a server before initialization can still stop the CLI. The timeout budget covers the investigation after connecting.

## Reproduce from PowerShell

With the environment in the [README](../README.md) and Ollama running locally

```powershell
$env:PYTHONPATH = "$PWD/src"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evaluation.bench checklist single full filtered compact adaptive rules candidate
.\.venv\Scripts\python.exe -m evaluation.contrast
.\.venv\Scripts\python.exe -m evaluation.ablate
```

Fresh measurements go to `reports/results/` and local evidence to `reports/bench/`. The committed snapshots remain unchanged. The ablation uses the candidate traces generated in the same workspace.

**Frozen configuration** — Ollama 0.40.26, qwen3:8b digest `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41`, thinking disabled, temperature 0, context 4096, output cap 48 tokens per choice. Eight tool attempts including retries, eight seconds per read, 60 seconds per investigation and one correction for a malformed choice. Final warm-up took 517 ms. The candidate uses one planning decision when applicable.

**Scope** — The 60 authored scenarios cover six families. Only the 30 development cases were run during this phase. [Phase 7](PHASE7.md) subsequently evaluated the reserved cases. The split integrity test checks metadata, not held-out predictions. Definitions are in source control and use a shared fixture generator. No external reviewer has audited the answer key. Treat Phase 7 as a reserved evaluation, not a secret third-party benchmark. No cloud model was used.

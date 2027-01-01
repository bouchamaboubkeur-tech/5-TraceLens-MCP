# Phase 16 · Protocol and reproducibility

## What was held out

The [Phase 15 reservation](reserve16.py) contains 30 synthetic pairs of application outputs, the input prompt and a reference answer for each pair. The SHA-256 digest was verified before running the models.

```text
34c6b3173373c4a25fbca40d9684c766aba24a2839b4e287d630385d10bb794c
```

Ten pairs each cover inventory, archive policy and receipt extraction. The reservation is reproducible and public. The cases were unused for Phase 15 tuning. It contains no latency samples, free-form investigation questions or independent human annotations. [Thirty investigation questions and goal labels](phase16_cases.py) were added in Phase 16 before running inference. Fifteen ask for one goal and fifteen ask for two. No question or outcome was replaced after seeing a response.

The two source archives are [Phase 14 before optimization](https://github.com/bouchamaboubkeur-tech/5-TraceLens-MCP/commit/1d5f98f90cfa77f477cf24713fafb70070cdab1f) and [Phase 15 after optimization](https://github.com/bouchamaboubkeur-tech/5-TraceLens-MCP/commit/01f5be30a99a6695338712c4d35c09158d0485d9). The agent code was frozen for all runs. The benchmark checks the archived investigator's file digest on startup.

## What was tested

Each version loads one seed per pair, with zero new variations. The production runner uses an in-memory HTTP transport to return the exact reserved baseline and candidate responses. A missing candidate becomes a simulated HTTP 503. Each project has one critical exact-match requirement, zero allowed new failures and no timing threshold. The expected decisions are 12 PASS (clean and repaired), 12 HOLD (new, boundary and persistent failures) and 6 INSUFFICIENT EVIDENCE (missing response).

The runner uses synthetic 100 ms baseline and alternating 90 or 110 ms candidate times for diagnostic questions only. Those values say nothing about application performance. The planner and investigation times in the report are real measurements.

The application outputs, deterministic grades and policy decision are shared by both providers within each agent version. The agent opens two read-only MCP stdio servers, clears the trace before each provider and allows eight tool attempts. The planner receives only an investigation question, summary counts, a requirement ID and the frozen planner's instructions and options. Neither provider receives the required plan labels or the verdict. The benchmark records a fingerprint of messages and options to check equivalence across providers and retries. The optimized host can correct a missing second goal. Raw model choice and executed plan are both retained.

This tests investigation, tool routing, verification and the release policy on fixed inputs. It does not measure free-form generation of new scenarios, live external application behavior, repeated-turn diagnostics, retesting or rubric grading. The Phase 15 generator changes cannot explain changes here.

## Providers and timing

- Local Ollama ran `qwen3:8b` with thinking disabled, temperature zero, 4,096 context and a 48-token prediction cap. The local model digest was `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41`.
- Groq ran `openai/gpt-oss-120b` with low reasoning effort, temperature zero and a 512-token cap including reasoning. Only the JSON action was requested. No reasoning text or credentials are recorded.
- Both models selected from the same constrained menu within each version. The providers have different tokenizers, runtime settings and serving hardware. Token totals are provider-reported usage, not directly comparable compute costs.
- Provider order alternates by reserved row. The optimized arm processes the cases in reverse order. The initial baseline used no artificial spacing. After 15 HTTP 429 responses, the hosted calls were spaced at least 6.1 seconds apart. This change affects availability. Do not attribute a change in rate limits to the agent optimization.
- Provider latency includes the client round trip and structured response parsing. Investigation time includes planning, evidence retrieval and host checks. Both exclude MCP startup, deliberate waiting between hosted calls and offline replay. Median and nearest-rank p95 use returned answers. Times include the first local model load. One sample per pair cannot characterize service performance.

## Scoring and gates

1. **Complete** requires a returned model choice, every requested diagnostic goal, the supporting MCP methods and a nonpartial report with verified citations. Extra actions are allowed. A different goal can incidentally collect related information without satisfying the requested plan.
2. **Exact** adds a restriction against extra goals. **Raw exact** compares the provider choice before any host correction. **Exact methods** compares the set of MCP methods. Multiple goals can share a method.
3. **Policy accuracy** compares Python decisions with the reserved condition labels. Data integrity, paired evidence IDs and each grade are recomputed offline. A blocking decision must cite P1 and have a failing candidate observation. **Diagnostic blocker support** separately checks whether the model-driven trace actually looked up the case, requirement and paired observation on a HOLD. A decision can be supported even if the requested investigation was incomplete.
4. **First attempt** includes unavailable responses in the denominator. The host can produce a fallback report but receives no credit for a missing model choice. **Recovered** includes only retries of unavailable requests. An incorrect returned choice is never replaced.
5. The 95% Wilson intervals are descriptive. Cases share templates and each domain has only ten examples. Paired gains and losses use the same case IDs. The 90% gate is for release decisions, separate from investigation completeness.

## Reproduce

From the repository root after installing the locked dependencies, replay the checked-in logs offline.

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m evaluation.phase16_audit
.\.venv\Scripts\python.exe -m pytest -q tests/test_phase16.py
```

The audit reconstructs the fixtures, reruns the deterministic policy, verifies the traces and findings, checks retry fingerprints and writes [summary.json](phase16_results/summary.json) and [CASES.md](phase16_results/CASES.md). It never contacts either provider.

For a new experiment use a fresh destination, local Ollama and a trusted Git checkout with both commits. The default runs Qwen only.

```powershell
$versions = @{before="1d5f98f"; after="01f5be3"}
foreach ($arm in "before","after") {
    $dir = "reports/repeat16-$arm"
    New-Item -ItemType Directory -Force $dir
    git archive --format=zip --output="$dir/src.zip" $versions[$arm] src
    Expand-Archive "$dir/src.zip" -DestinationPath $dir -Force
    $env:PYTHONPATH = "$dir/src"
    .\.venv\Scripts\python.exe -m evaluation.phase16 $arm --out reports/repeat16
}
```

For an optional hosted comparison supply a process-local `GROQ_API_KEY` and append `--providers qwen groq`. A second invocation with `--retry` requests only missing responses, capped at three attempts. Fresh runs use the paced adapter. Model results and timings may vary.

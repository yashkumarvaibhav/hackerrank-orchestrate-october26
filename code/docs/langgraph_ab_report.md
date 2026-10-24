# LangGraph A/B orchestration experiment

Baseline: `0939eacb681c41cf0003747edbc9fee39eb2f9da`. Experiment branch: `exp/langgraph`. No merge.

## Result and recommendation

**Drop for now.** LangGraph preserves the output and public-sample scores but adds 1.157 s (+5.61%) to median full-process time versus original main on this machine. It makes the route visible, but this thin wrapper adds no new recovery, checkpointing, parallelism or investigation behavior. The current evidence/attribution limitations are unchanged. Keep the experiment available for review; do not merge it on these results.

## Guards

- PASS: no provider credentials in worker environments, no root `.env` copied, full live-response replay with `cache_only=True`; no deterministic fallback.
- PASS: original main, extracted Python stages and LangGraph each replayed all 518 requests five times with identical output bytes.
- Output SHA-256: `2c4825f270da962694224616a08ff43e5dd5299ea634f8142c1a0298a27a4630`.
- PASS: complete scoring results match exactly for all 32 public samples, strict and relaxed, across all three implementations.
- PASS: baseline 69 tests and experiment 74 tests; all seven existing synthetic evaluation cases pass.
- PASS: zero attempted HTTP, DNS or socket connections in guarded workers, CLI and tests; zero new provider-call events. Unit-test HTTP is mocked.
- No additional model calls, input/output tokens or API cost were incurred by experiment replay. Historical provider usage remains separate.

## Sample metrics (identical in all arms)

- Strict: status 93.75%; step 61.54%; field 71.94%; sequence 31.25%; unordered step F1 90.76%.
- Relaxed: status 93.75%; step 68.72%; field 77.80%; sequence 40.62%; unordered step F1 93.15%.

## Timing

Python: `3.12.3 (main, Aug 31 2026, 10:18:26) [GCC 13.3.0]`. Same interpreter/environment, copied caches and participant dataset, 5 fresh processes per arm; A/B order alternates. Main is executed from a tracked-file snapshot of the exact commit. Full-process wall time includes interpreter/import startup, initialization, all 518 audits and serialization; it excludes dependency installation. The benchmark worker uses module APIs and excludes the CLI usage/diagnostic-report writes. Sample evaluation and tests are outside these timings.

- main: median wall **20.634 s**; range 18.902–22.310 s; median initialization 9.033 s; audit 11.352 s; internal total 20.443 s.
- python: median wall **19.935 s**; range 17.911–22.965 s; median initialization 9.575 s; audit 10.743 s; internal total 19.743 s.
- langgraph: median wall **21.791 s**; range 21.262–25.721 s; median initialization 9.227 s; audit 12.845 s; internal total 21.392 s.

Separate CLI smoke run: 29.806 s, cache mode with no fallback. This includes CLI report writes and is not a paired timing measurement.

Graph versus shared Python stages: +1.856 s (+9.31%) median wall time. These are local cache-warm measurements on a shared host, not a statistical claim or a live-provider latency benchmark. Individual component medians need not sum to the median total.

## Implementation and dependencies

- `audit/langgraph_engine.py` compiles a StateGraph once per engine and delegates eight nodes to shared stage methods extracted from `AuditEngine.audit`.
- Intent can short-circuit to validation; validation conditionally enters the investigator. The existing investigator owns its bounded tool loop and single recursive replan. Policy assessment still runs in the existing planner; the policy node prepares retention obligations.
- `--orchestration langgraph` is the experiment CLI default. `--orchestration python` is the extracted direct-run control. Module Config defaults remain Python for compatibility.
- Provider transport, cache-key logic, prompts, `live.py` and investigator tool loop are unchanged. Shared validation also checks the existing serialization contract before investigation.
- Direct dependency: `langgraph==1.2.17`. 37 transitive packages (38 total) are recorded exactly in `code/requirements-lock.txt`, including langchain-core, langsmith, langgraph-checkpoint, langgraph-prebuilt and langgraph-sdk. No LangChain model wrappers are used.
- `.venv/` is at the worktree root and ignored. `.cache/` is an independent filesystem copy. The README diagram comes from `get_graph().draw_mermaid()` without a remote renderer.

## Reproduce and inspect

```bash
.venv/bin/python -m pip install -r code/requirements.txt
.venv/bin/python code/evaluation/langgraph_ab.py --baseline ../hackerrank-orchestrate-october26 --repeats 5
```

Raw timings, exact scorer results, test logs and CLI summary live in ignored `.cache/langgraph-ab/`; the harness regenerates this report. The baseline checkout is read only apart from the explicitly requested shared conversation log. Its source, output, evaluation reports and cache are not changed. The worktree historical `log.txt` is not appended. No dataset, environment, cache or credentials are added to the experiment commit.

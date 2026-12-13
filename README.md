<p align="center"><img src="assets/hackerrank-certificate.gif" alt="HackerRank Orchestrate, October 2026: certificate of achievement, final rank 54 of 4,094" width="560"></p>

**Solo entry by Yash Kumar Vaibhav to HackerRank Orchestrate, October 2026 (24 hours): final rank 54 of 4,094.** The tag [`submission`](https://github.com/yashkumarvaibhav/hackerrank-orchestrate-october26/tree/submission) is the frozen entry (`183232c`); [`log.txt`](log.txt) is the development transcript submitted with it. One later commit adds this header and the certificate.

---

# Ghost Data Still Exists — deletion-audit agent

For each request in `dataset/deletion_requests.csv` the agent decides whether the person actually asked for deletion, reconstructs what still exists at the case's `audit_at` time, applies the deletion rules, and writes `output.csv` (`case_id,deletion_status,steps_json`) with findings, an ordered remediation plan and verification checks. Rows follow the order of `deletion_requests.csv`.

**Division of labour.** Language models read messy inputs and flag leads: request intent in many languages, screenshots and PDFs, a second opinion on each draft plan, and bounded read-only evidence lookups. Deterministic code owns everything that decides the answer: identity resolution, evidence indexing, the cutoff-time state of every resource, policy, step ordering, status and serialization. Every model-proposed fact must pass source, identity and cutoff checks before it is used, and a model can never write a status or a step.

## Setup

- Python 3.10+ (developed and tested on 3.12). The code uses only the standard library; there is nothing to `pip install`. SQLite with JSON support (bundled with Python) reads the SQL snapshots.
- `pdftotext` and `tesseract` on `PATH`, **only for a live run on new evidence**. The text extracted from the 15 PDF/PNG evidence files (default OCR and the second `--psm 6` pass) ships in `code/replay/extracted_text.json`, keyed by file SHA-256, and is read after the local cache and before any tool is run, so the default replay needs only Python. Missing manifest-listed files produce a warning and an `extraction_errors` entry instead of stopping the batch. If a needed tool is missing, fails or times out, one warning names it, that file's text is treated as empty, the failure is recorded in `extraction_errors` (the case is flagged `artifact_extraction_errors`) and the run continues. On Debian/Ubuntu: `sudo apt-get install poppler-utils tesseract-ocr`.
- The challenge `dataset/` directory next to `code/` (it is not part of `code.zip`).

## Run

```bash
python3 code/main.py
```

This reads `dataset/` and writes `output.csv` in the repository root.

- **No API keys (the default in a fresh checkout): replay.** Every model response is served from `code/replay/responses.json` and every extracted evidence text from `code/replay/extracted_text.json`; the former is a snapshot of the 2,816 model response/control records used by the final refreshed run (2,517 for the 518 requests, 299 more for scoring the public samples). No network access, no model call, and the result is byte-identical to the submitted `output.csv` in about 2–3 minutes. Code still re-reads all participant evidence, dispatches the tools and validates every fact; the snapshot holds model responses only, not decisions. If a request is not in the snapshot (for example after a prompt edit), the stage is reported loudly as unavailable and the code decision for that case is kept.
- **With keys: live.** Put `GEMINI_API_KEY`, `MISTRAL_API_KEY`, `GROQ_API_KEY` and `CEREBRAS_API_KEY` in a `.env` file in the repository root (or export them). Requests that the snapshot or the local cache already answers are still reused, and providers are called only for the rest. For a fully fresh generation, remove `code/replay/responses.json` and pass a new `--run-id`, for example `python3 code/main.py --live --run-id my-run --token-cap 15000000`.

Other commands:

```bash
python3 -m unittest discover -s code/tests -v        # 143 tests, about a second
python3 code/evaluation/main.py                       # score the 32 public samples (strict and relaxed) and run the custom cases; works keyless from the snapshot
python3 code/evaluation/verify_clean_replay.py        # clean-copy, no-key, network-blocked replay check (about 5 minutes)
python3 code/main.py --cache-only                     # replay with no network at all and no live fallback
python3 code/main.py --live --rerun-degraded ...      # re-run only cases whose model stage was unavailable (needs the previous run's checkpoint)
```

`--deterministic` runs the code-only ablation without any model; it prints `WARNING: DETERMINISTIC FALLBACK` and is not the submitted configuration. A run also writes summaries (`code/evaluation/full_run*.json`, `degraded_cases.json`); a keyless replay writes its usage report under `.cache/` and leaves `code/evaluation/usage_report.md` untouched.

## Pipeline

```mermaid
flowchart TD
    intent -->|Applicable or unresolved| identity
    intent -->|Resolved non-deletion| validate
    identity --> evidence --> state --> policy --> plan --> plan_reviewer --> validate
    validate -->|Review flags or unresolved evidence: handoff| investigator
    validate -->|Otherwise| result[Return decision]
    investigator -->|Validated facts or quoted intent| replan[Code replan and validate]
    investigator -->|No accepted changes| result
    replan --> result
```

Plain Python stages (`stage_*` in `code/audit/engine.py`):

1. **intent**: is deletion requested? Regex plus two independent model opinions; disagreement or ambiguity is routed to investigation. Access, correction, export and marketing requests become `NOT_APPLICABLE` with `[]`.
2. **identity**: the request email is resolved to a stable user through the current snapshot and the audit-log history, producing every current and historical email, phone, hash and user reference.
3. **evidence**: an index over system activity, SQL snapshots (primary and replicas), logs, JSON, text, PDFs (clean `pdftotext`) and PNG screenshots (vision plus local OCR). Evidence is linked to the user only through grounded identifiers; the file manifest never decides membership.
4. **state**: the state of each linked resource at `audit_at`, using only observations captured and observed at or before the cutoff. Workflow results and reported statuses are treated as claims.
5. **policy** and **plan**: `deletion_rules.csv` decides the treatment of each copy (delete, redact, anonymize, retain, tombstone, block restore, disable a flow); the planner emits findings, then remediation (flows and restores first, downstream copies before sources), then verification, in the contractual order.
6. **plan_reviewer**: a model sees the draft and the eligible observations and may return evidence-linked flags (`possible_missing_resource`, `policy_mismatch`, `unsupported_step`, `ok`). Flags are leads, never steps.
7. **validate** and **investigator**: validated flags, unresolved intent or missing attribution hand off once to a read-only tool-using investigator (at most six dispatches per case). Its candidate facts pass source, identity and cutoff validation, then code replans once.

## Agents and models

Roles and fallback chains are in `code/llm_config.json`; each chain is tried in order.

| Role | Models (in order) | Why |
| --- | --- | --- |
| media (PNG screenshots, PDF text) | Gemini 3.8 Flash, Gemini 3.1 Flash-Lite, Ministral 14B | Needs vision. In controlled checks Gemini 3.8 returned 503s or timed out on a test PNG while Flash-Lite read it in seconds, hence the fallback; the final run used Flash-Lite. |
| intent | Ministral 14B, Groq gpt-oss-20b | Small, cheap and multilingual; classifies every unique request text in batches. |
| comparison | Groq gpt-oss-20b, Cerebras gpt-oss-120b | A different provider and family than `intent`, so a shared mistake is less likely; disagreement triggers investigation. |
| plan_reviewer | Ministral 14B, Cerebras gpt-oss-120b | Short structured judgement over a compact brief; runs on every authorized case. |
| investigator | Cerebras gpt-oss-120b, Groq gpt-oss-120b, Ministral 14B | Needs reliable tool calling over several rounds; the larger open-weight model first, with other providers as rate-limit fallbacks. |

These choices rest on cost, free-tier availability and observed behaviour, not on a controlled model ranking; `code/docs/decisions.md` records the alternatives and measurements.

## Scalability and robustness

- **Content-addressed cache.** A request's identity is a hash of its role, canonical inputs, tools, schema and generation settings, excluding time, retries, paths and run ID. The first successful response is pinned, so reruns cannot drift when providers change. Wire-level responses are cached separately and each case's candidate facts are isolated from other cases.
- **Resumable runs.** A logical run (`--run-id`) keeps an append-only call ledger and a persistent token budget under `.cache/`; repeating the command resumes with cached completions. Files are written atomically. `--rerun-degraded` recovers cases with unavailable intent, comparison, media, reviewer or investigator stages from a complete checkpoint. A media outage conservatively marks every applicable case because unread evidence may hide its subject link. One process should write a run/cache directory at a time.
- **Rate-limit-aware fallback.** Malformed HTTP 200 response envelopes are rejected before caching and advance to the next configured model. HTTP 429 moves immediately to the next configured model and records `Retry-After` as a persisted cooldown; numeric quota headers are kept so exhausted buckets are skipped; a full local per-minute token window advances to the next target; 5xx and transport errors get bounded backoff and fallback.
- **Cooldown waits.** If every eligible target is only cooling down, the controller waits for the earliest expiry (up to 600 s per completion, in sleeps of at most 30 s) without spending retries or tokens.
- **Token caps.** A persistent global cap (`--token-cap`, default 200,000; 15,000,000 for the historical baseline; 3,000,000 for the current refresh) charges a conservative reservation before every attempt and stops new inference when reached. Smaller hard caps apply per case (45,000 for the reviewer), for the reviewer (4,000,000) and for optional alias interpretation (12,000), plus output limits (600 tokens for the reviewer, 1,500 for the investigator) and at most six tool dispatches per case.
- **Outage degradation.** If a model stage is unavailable after retries, the case keeps its code-derived decision, the stage is recorded as unavailable and listed in `degraded_cases.json`, and the batch continues. Cache misses without keys degrade the same way and print a warning.
- **Deterministic output.** Ordering, JSON serialization and tie-breaking are fixed; the clean-replay check runs two hash seeds and requires identical bytes.

## Evaluation

All numbers are on the 32 public samples (`dataset/sample_output.csv`); the full 518 have no public labels. Full details, seven custom cases and failures found are in [`code/evaluation/evaluation_report.md`](code/evaluation/evaluation_report.md).

| Attribution | Status | Step | Field | Sequence | Unordered step F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| strict | 100.00% | 66.67% | 75.46% | 34.38% | 91.97% |
| relaxed (used for `output.csv`) | 100.00% | 76.92% | 83.37% | 50.00% | 94.88% |

*Strict* also requires the evidence that links a resource to the user to be available at `audit_at`. *Relaxed* lets later evidence establish who owned an earlier resource; every state assertion and citation must still be captured and observed at or before `audit_at`. Relaxed recovers more grounded resources on the samples, but it departs from the strictest reading of the availability rule, which is why both are reported. The submitted `output.csv` has 351 `INCOMPLETE`, 157 `COMPLETE` and 10 `NOT_APPLICABLE` rows.

## Cost

The account-ownership refresh `account-outcome-20261025` made 386 additional HTTP attempts and measured 1,388,547 new tokens (2680.59 per evaluation request), with a paid-equivalent estimate of $0.316628. Including the two previously reported logical runs, measured consumption is 10,774,530 tokens and estimated paid equivalent is $2.385526. Actual cost is assumed $0 on free tiers, without billing verification. Per-model and full/sample-scope accounting is in [usage_report.md](code/evaluation/usage_report.md). A keyless replay makes zero fresh model calls.

## Known limitations

- Zero degraded cases means no unavailable provider/cache stages. The refreshed run separately records 82 cases with invalid investigator results (82 attempts); these results are discarded under the existing validators. Per-status counts and invalid alias interpretations are reported in full_run.json and evaluation_report.md.
- Sample sequence accuracy is 34–50% and step-level accuracy 67–77%: some expected retained-record checks and resource links are not recovered, so scores for the 518 hidden rows may differ from the samples.
- Where workflow evidence cannot assign a resource to one person (379 of 518 cases have ambiguous candidates), the resource is left out rather than guessed.
- Applicable cases with no observed violation and no recoverable verification are `COMPLETE` with `[]`, following the organizers' clarification.
- PNG and PDF reading depends on vision models plus OCR cross-checks; ungrounded candidates are dropped (the final run accepted 28 of 50 candidate facts across 15 media files), so some facts visible to a human are missing.
- Live runs on free tiers are bounded by provider quotas and cooldowns; a fresh live run is much slower than a replay and is not bit-reproducible, which is why the response snapshot is shipped.
- Changing prompts, schemas, tools or settings changes request identities, so the snapshot will no longer match those requests.

## Layout

`code/main.py` entry point · `code/audit/` engine, evidence index, policy, planner, providers, replay · `code/prompts/` role prompts · `code/knowledge/` source-linked policy notes · `code/replay/` response snapshot · `code/tests/` · `code/evaluation/` scoring, reports, replay check · `code/docs/decisions.md` design decisions.

The preceding legal-service and escaped-log refresh changed exactly eight rows, with no status changes. Every step delta and its source evidence is listed in [data_fix_report.md](code/evaluation/data_fix_report.md).

The account outcome tie-breaker adds exactly 68 account absence-verification steps in 68 rows, with no status changes or removed steps. Outcomes select a unique owner only; evidence still establishes state. The six relaxed sample additions all match the public expected output.

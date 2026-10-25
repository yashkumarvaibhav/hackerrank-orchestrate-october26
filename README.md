# HackerRank Orchestrate - October 2026

## Plain Python orchestration

The pipeline uses named `stage_*` methods in `AuditEngine`. Provider calls,
caching and the bounded investigator remain behind the same interfaces.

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

Every authorized case enters `plan_reviewer` after code drafts the plan. The
reviewer sees identity aliases, draft steps and eligible observations, with the
same bounded read-only tools as the investigator. It returns evidence-linked
`possible_missing_resource`, `policy_mismatch`, `unsupported_step` or `ok` flags.
Validated concern flags create an explicit `reviewer_handoff` to the existing
investigator. Its new candidate facts pass source, identity and cutoff validation
before code reconstructs state and replans once. Reviewers cannot write facts,
steps, status or intent. An unsupported flag never creates an output step.

Non-deletion skips review; unresolved intent enters investigation first. A replan
retains its original review and cannot loop into investigation again. If the
investigator first resolves authorization positively, the authorized replan is
reviewed too. Its new review may hand off once, retaining the accepted intent
correction; the resulting code replan cannot create another review loop.

The [decision record](code/docs/decisions.md) lists alternatives and measured results.
The [retained-change evaluation](code/evaluation/evolution_report.md) archives the earlier comparison of all
518 predictions and both sample modes against `0939eac`.

The [archived LangGraph A/B report](code/docs/langgraph_ab_report.md) records why
we retained the plain Python stage split and dropped the graph dependency.

## Run the full agent

```bash
python3 code/main.py
```

The explicit reviewer command below generates the current root `output.csv`; the unflagged command retains the smaller historical default cap. The default runs the complete agent: it loads the ignored root `.env`, replays matching live responses from disk, and calls providers for cache misses when credentials exist. Without keys it tries the live cache; if a complete agent replay is unavailable, it prints **WARNING: DETERMINISTIC FALLBACK** and labels the run accordingly. Provider and budget failures remain visible. The explicit `--deterministic` flag runs the deterministic ablation.

Requirements: Python 3.10+, SQLite JSON support, Poppler's `pdftotext`, and Tesseract. All Python code uses the standard library; no dotenv or provider SDK installation is required. On Debian/Ubuntu the external programs are in `poppler-utils` and `tesseract-ocr`.

Put `GEMINI_API_KEY`, `MISTRAL_API_KEY`, `GROQ_API_KEY` and `CEREBRAS_API_KEY` in root `.env`, or export them. The literal loader accepts quoted values and optional `export`, preserves existing environment values, and never executes shell expressions or prints credentials. `.env` and `.cache/` stay ignored.

```bash
python3 code/evaluation/main.py
python3 -m unittest discover -s code/tests -v
python3 code/main.py --cache-only
```

The evaluator scores the 32 public requests in both attribution modes, writes the required evaluation/usage reports, and creates `code/evaluation/accuracy_report.md` with per-file media acceptance, the diff of all 518 predictions against local baseline commit `d89eee4`, and the remaining coverage limitations. Expected public steps and baseline predictions are read by evaluation code only, after engine initialization; prediction modules cannot load them.

## Structured agent contracts

Every file in `code/prompts/` states its role, inputs, rules for untrusted data,
exact JSON schema, refusal/abstention conditions and one fictional example.
`response_schemas.py` defines the same schemas; tests compare the literal prompt
schemas and validate their examples. This includes alias interpretation and the
focused intent scope review. Additional status/step fields are rejected locally.
Shape validation complements the existing quote, source, identity, temporal and
policy checks; a well-formed response is never accepted as evidence by itself.

The transport passes JSON Schema via `response_format` on supported final-answer
turns. Mistral accepts it with tools; Groq and Cerebras tool turns keep the tool
protocol, followed by a separate schema-only final turn when needed. Gemini's
compatibility and native paths carry the same schema for media. Schema, tools,
prompt and settings all participate in cache identity and budget reservation.
The transport requests best-effort schema mode for portability with optional fact
fields; local validation is mandatory even when a provider constrains decoding.
See the [Mistral contract](https://docs.mistral.ai/studio/conversations/structured-output/custom),
[Groq tool restriction](https://console.groq.com/docs/structured-outputs) and
[Cerebras portability guidance](https://inference-docs.cerebras.ai/capabilities/structured-outputs).

## Source-linked policy knowledge

`code/knowledge/index.md` links 15 policy-rule notes and four cross-cutting concepts.
Each Markdown file has YAML frontmatter with a type and participant-source links.
The read-only investigator tool `read_knowledge(topic)` reads allowlisted topics;
`index` lists them. Rules returned alongside a note come from
`dataset/deletion_rules.csv`, which remains authoritative. Rule snapshots and the
index are checked against the CSV when the bundle loads and in tests. Notes are
policy interpretation, never evidence of a person's data. JSON-valued YAML
frontmatter keeps this bundle dependency-free. Intent-only reviews still use
only the identity tool; they do not need policy retrieval.

## Provider roles and media

Default role settings are in `code/llm_config.json`; `--llm-config PATH` selects another configuration. Each role has an ordered provider/model list:

- Media: Gemini `gemini-3.8-flash`, then Gemini `gemini-3.1-flash-lite`, then Mistral `ministral-14b-latest`.
- Intent: Mistral `ministral-14b-latest`, with Groq fallback.
- Comparison: Groq `openai/gpt-oss-20b`, with Cerebras fallback.
- Plan reviewer: Mistral `ministral-14b-latest`, then Cerebras `gpt-oss-120b`.
- Investigator: Cerebras `gpt-oss-120b`, with Groq `openai/gpt-oss-120b` fallback.

Production uses OpenAI-compatible chat requests. The controlled diagnostic also tests Gemini's native route, isolated by a distinct cache key. Gemini 3.8 text inference succeeded, but tested PNG requests returned 503/timeouts; Flash-Lite read the same original 1800×1150 PNG in seconds and recovered `areed1433@gmail.com`. Removing JSON mode, changing reasoning options, and testing the native route did not establish a unique cause for the 3.8 image failures. The request controls and latency/token measurements are recorded in the accuracy report. Reproduce the optional controlled check with `python3 code/evaluation/probe_media.py --file-id evidence_32 --ignore-cooldown`; successful variants reuse their caches, and failed variants make one attempt each.

PNGs use one vision request per model/prompt/image cache key. The prompt does not supply OCR as a whitelist. Subject and resource must be corroborated together by local OCR or a coherent single-subject screen. Resource OCR allows one edit, or two edits only when the catalog match is unique; another valid ID is never corrected into a different record. Catalog membership alone cannot establish a fact. A rejected PNG candidate may use one cached secondary psm6 OCR layout; each view must ground the pair independently. Normalized phone tokens retain their type during pairing. A non-indexed business identifier stays unresolved and cannot supply another person's resource state. Unknown identifiers, invented IDs and mixed-customer facts are rejected or discarded individually without throwing away independently grounded fields. State, timestamp and policy checks remain code-owned.

PDFs use one request containing clean `pdftotext -layout` output for the entire document. They are not rendered or OCRed. Verbatim text spans and source dates validate these facts. An order statement or legal retention row without a deletion resource ID is stored as a cited context fact; it cannot manufacture an account/legal-hold ID or an output step. The signed security extract supplies a real security-resource observation. Acceptance reports distinguish observations, ownership links and context.

All unique public request texts are classified in batches using Ministral and compared with Groq and the regex. Flagged cases enter read-only investigation with at most six dispatches. Missing account attribution and unavailable state receive up to three exact-alias searches; optional interpretation has a persistent 12,000-token ceiling inside the global 200,000-token cap. `--no-alias-investigation` reproduces the ablation. Cached interpretations remain reusable at the cap. Negative or null intent overrides receive a focused scope check when they conflict with explicit intake; deletion-audit confirmation and scoped identity removal remain applicable. Accepted candidate facts feed the index and code replans the affected case. Models cannot choose final status or serialize steps.

## Empty-evidence status convention

For a resolved deletion authorization with no observed violation and no available
verification, the participant implementation returns `COMPLETE` with `[]` and
keeps `no_observed_violation_no_verification` plus evidence/ownership gaps in
diagnostics. The official [sample answers](dataset/sample_output.csv) mark
`case_02` and `case_04` COMPLETE, while our index cannot recover all their checks.
Those answers contain one and two verification steps; they do **not** specify
empty arrays. Our convention matches their statuses without inventing missing
checks. It is an explicit implementation approximation, not an organizer rule or
proof of exhaustive deletion. Unresolved authorization is boundedly re-checked
and otherwise flagged `INCOMPLETE` with `authorization_unresolved` diagnostics.
Non-deletion requests remain `NOT_APPLICABLE` with `[]`.

Organizer files (`AGENTS.md`, `problem_statement.md`, `dataset/`) are immutable.
`AGENTS.md` is restored exactly to `acb3dfc`; regression tests protect their bytes.
Implementation conventions belong in this README and `code/docs/decisions.md`.

## Attribution choice and measured limitations

Default `--attribution relaxed` permits later evidence to establish ownership of an earlier resource; **every state assertion and citation still requires both capture and observation at or before `audit_at`**. Use `--attribution strict` to time-filter ownership as well. Relaxed ownership is the previously selected experiment and differs from the original strict availability contract.

Current public-sample results:

- Strict: status **100.00%**, sequence **31.25%**, unordered step F1 **90.76%**.
- Relaxed: status **100.00%**, sequence **40.62%**, unordered step F1 **93.15%**.

The relaxed choice retains more grounded resource associations and produces the higher sample sequence/F1 scores. These scores do not measure hidden-label full-dataset accuracy. Missing mappings, ambiguous workflow windows and unavailable pre-cutoff snapshots remain explicit diagnostics. A coverage gap alone does not turn COMPLETE into INCOMPLETE. The accuracy report lists every COMPLETE row still carrying the requested flags, the account links recovered from unused local references/log traces, and any status changes supported by newly observed violations.

The latest [correctness review](code/evaluation/review_report.md) records the regression tests, before/after scores, per-row causes and measured tokens.

## Reviewer budgets and replay

The reviewer uses one optional read-only dispatch by default (configuration allows at most two) and 600 output tokens per
response. Persisted conservative reservations enforce 45,000 tokens per case and
attribution mode, and 4,000,000 reviewer tokens per logical run; retries and fallback
attempts count, while cache hits cost zero new tokens. These limits are inside the
global run cap. Hard budget exhaustion stops new inference immediately and records the blocked case stage as unavailable. If every provider fails,
the case stage is recorded as `unavailable`, never `ok`, and the code decision is preserved. `flags=[]` is a recorded abstention, never proof of completeness.
A brief includes at most 36 draft steps, 18 eligible observations and 12 aliases;
future actions use explicit target_state and FUTURE_AFTER_REMEDIATION labels;
omission counts tell the reviewer to use tools. Every flag cites inspected,
pre-cutoff evidence; code rejects fabricated fields, resource IDs and citations.

A fresh all-case reviewer experiment requires a larger explicit global budget than
the earlier selective agent. Use `python3 code/main.py --live --run-id reproducible-full-v2
--token-cap 15000000` to run or resume it, then the same run ID and token cap with `--cache-only` to
replay. The ordinary 200,000-token default is unchanged. The execution report counts
reviewer, investigator and alias interpretation separately from routed cases.

## Caching, limits and usage

The default logical run ID is `audit-agent`, with a persistent **200,000-token** ceiling; configure `--run-id` and `--token-cap` explicitly for another experiment. Repeat the same command to resume. Agent requests first use a provider-independent content hash of their role, canonical inputs, tools and generation settings. The first successful response is pinned, so later provider availability or wire-cache population cannot select another response. A separate wire cache retains provider/endpoint-specific responses. Case facts use isolated overlays; validated candidates cannot change another case’s inputs. Tool-call IDs and argument serialization are canonical, and final JSON turns are independent of provider schema flags. `--cache-only` makes no network calls and loudly records any missing agent response as an unavailable stage. One process at a time should write a run/cache directory.

The investigator fallback order is Cerebras `gpt-oss-120b`, Groq `openai/gpt-oss-120b`, then Mistral `ministral-14b-latest`; every target uses the same tools, validation and caps. Review/investigation retry an exhausted provider chain up to twice more with 1s/2s backoff, preserving the same tool history and dispatch count. If the stage remains unavailable, partial facts are discarded, the existing code decision is retained, and the next case runs. `code/evaluation/degraded_cases.json` and the final summary list affected case IDs and stages for rerunning. When all eligible targets are temporarily cooling down, the controller waits for the earliest expiry for up to 600 seconds per completion, using sleeps of at most 30 seconds. Waiting consumes neither HTTP retries nor token reservations. Genuine failures still use bounded provider/case retries; an exhausted wait or retry budget remains explicit. Cache-only misses remain visible errors.

Use `python3 code/main.py --live --rerun-degraded --run-id reproducible-full-v2 --token-cap 15000000` to recover only unavailable cases from a matching complete output/diagnostics checkpoint. Other rows and diagnostics are retained. Recovery saves the merged 518-row output after each pass, attempts up to five passes, and lists any remaining failures. Repeat the same command for another bounded recovery round.

A full local investigator TPM window also advances to the next configured target; no provider limit is raised. Mistral required-tool turns omit response_format because that combination returned API error 3051 in a measured probe; auto-tool and final JSON turns retain structured output where supported, and local validation always applies.

HTTP 429 advances immediately to the configured fallback and persists Retry-After as a cooldown. Only allowlisted numeric quota headers are retained; exhausted buckets are skipped proactively. HTTP 5xx and transport errors receive bounded backoff and fallback. A repeated transient failure creates a ten-minute provider/model cooldown. Groq retains **8,000 TPM**. TPM admission estimates for all providers use one quarter of the text byte bound plus the output limit; provider 429s enforce the actual quota, and in-flight windows settle to measured usage. Durable token budgets always reserve the full conservative byte bound. A hard reservation is persisted before each request. Failed/interrupted calls with no reported usage keep their conservative reservation; the cap stops before the next call, and successful cached responses remain replayable at the cap.

`code/evaluation/usage_report.md` comes from the append-only `.cache/audit/runs/<run-id>/calls.jsonl` ledger. It records each real attempt, latency, cache hit, provider/model and reported tokens. Thinking tokens are included through provider total-token usage. Accounting corrections share the original attempt ID and do not add a call. Actual API cost is shown as $0 under the supplied free-tier assumption; configured paid-equivalent estimates cover measured tokens. Unknown error usage and its budget reservation remain separate.

`code/audit/` contains the deterministic loaders, identity history, evidence adapters, cutoff reconstruction, policy, planner, workflow attribution and serializer, plus `providers.py`, `live.py` and `semantic.py`. Prompts live in `code/prompts/*.md`. Dataset files are untouched, credentials/caches must not be packaged, and no organizer truth or case/resource suffix mapping is used.

## Ghost Data Still Exists

Build an AI agent that audits whether a user's personal data was actually deleted.

A deletion workflow may report **Complete** while data still exists in databases, logs, support attachments, exports, search indexes, archives, or backups. Sync and restore processes may also bring deleted data back.

For each request, the agent must first determine whether deletion was actually requested. It then returns `COMPLETE`, `INCOMPLETE`, or `NOT_APPLICABLE`, reports any remaining data or recreation risk, and produces the ordered remediation and verification steps required to finish an authorized deletion safely.

Read [`problem_statement.md`](./problem_statement.md) for the complete challenge contract.

---

## Quick Start

Clone the repository and move into the project directory:

```bash
git clone https://github.com/interviewstreet/hackerrank-orchestrate-october26.git
cd hackerrank-orchestrate-october26
```

Start your AI coding tool from the **repository root** so it automatically reads [`AGENTS.md`](./AGENTS.md) and logs your session turns to `log.txt` in the root directory.

Build your solution in `code/main.py`, or use another language and document its setup and run command clearly in your README.

Your solution must:

- Read the input files from `dataset/`
- Generate one prediction row for every request in `dataset/deletion_requests.csv`
- Write the final predictions to `output.csv` in the repository root

Run the full agent with:

```bash
python3 code/main.py
```

The blank template at `dataset/output.csv` is provided as a reference. Your final generated file for submission must be the root-level `output.csv`.


## Dataset

All participant-facing files are in `dataset/`:

| File | Contents |
| --- | --- |
| `deletion_requests.csv` | 518 requests |
| `sample_deletion_requests.csv` | 32 sample requests |
| `sample_output.csv` | Correct sample answers |
| `user_identities.csv` | Current user identities |
| `user_audit_log.csv` | Historical identity changes |
| `system_activity.csv` | Activity across services and data processes |
| `deletion_rules.csv` | Required treatment for each data category |
| `evidence_files.csv` | Manifest of supplied evidence files |
| `output.csv` | Blank output template |

Evidence is stored under `dataset/evidence/` and may include PDFs, images, logs, JSON, plain text, or SQL snapshot exports. SQL captures may contain a primary database, regional replicas, a reporting replica, or a failover replica so replication drift can be investigated directly. The `.sql` files are readable as text and executable with SQLite.

Only `deletion_requests.csv` requires answers. The other files provide evidence and context.

---

## Output

Create `output.csv` with these columns in this exact order:

```text
case_id,deletion_status,steps_json
```

Produce exactly one row per request. `deletion_status` is `COMPLETE`, `INCOMPLETE`, or `NOT_APPLICABLE`. `steps_json` is an ordered JSON array containing findings, remediation actions, and verification checks. Use an empty array (`[]`) for `NOT_APPLICABLE`. Evidence references may be a `file_id`, `activity_id`, or `audit_id`. Determine the resource state at `audit_at` from the available evidence; reported workflow statuses and operation results are claims. Use `dataset/sample_output.csv` as the format reference.

The final file must contain 518 data rows in the exact order of `dataset/deletion_requests.csv` (plus the header row), following the organizer-confirmed ordering contract. The grader parses `steps_json` as JSON, so object-key order and whitespace do not matter; array order does. Order findings, remediation, and verification in that phase order. Within a phase, follow the operation order in the problem statement, then sort by `system_id` and `resource_id`.

---

## Evaluation

`output.csv` will be compared with hidden canonical answers. Scoring considers:

- deletion assessment accuracy;
- current and historical identity resolution;
- discovery of remaining data and recreation risks;
- correct policy application and evidence references; and
- completeness and ordering of remediation and verification steps.

Your `code.zip` must include:

```text
code/evaluation/evaluation_report.md
code/evaluation/usage_report.md
```

- `evaluation_report.md` must cover case, row, field, and sequence accuracy, at least three additional evaluation cases created by you, failures found, and improvements made.
- `usage_report.md` must cover the final full-dataset run, including model providers and names, model calls, input and output tokens, total and average tokens per request, and estimated total and per-request cost. Include per-model and overall totals when using multiple models.

**Important:** Place `evaluation_report.md` and `usage_report.md` inside `code/evaluation/` (matching `code/evaluation/main.py` in this starter layout), write your complete evaluation metrics, custom evaluation test cases, and token/cost breakdowns directly inside those Markdown files, and keep prompts in source code or Markdown files. Automated code evaluation ignores raw data files (`.csv`, `.tsv`, `.json`, `.jsonl`, `.sql`, `.log`), so content stored only in those formats will not be visible to the code judge or AI interviewer.

---

## Chat Transcript

This repository includes [`AGENTS.md`](./AGENTS.md), which instructs compatible AI coding tools to append conversation summaries to `log.txt` in the repository root:

| Platform | Path |
| --- | --- |
| macOS / Linux | `<repo root>/log.txt` |
| Windows | `<repo root>\log.txt` |

- Always launch your AI coding agent from the repository root (or explicitly ask it to read `./AGENTS.md` first) so every turn is logged to `log.txt` with the required `User Prompt`, `Agent Response Summary`, `Actions`, and `Context` sections.
- Upload `log.txt` directly as your `chat_transcript` submission on HackerRank.
- Do not include API keys, tokens, credentials, or secrets in prompts, code, configuration, or `log.txt`.

---

## Packaging `code.zip` and Submission

| Item | Description |
| --- | --- |
| `code.zip` | Runnable solution, prompts, configuration, `README.md`, and `evaluation/` reports |
| `output.csv` | One answer row for each of the 518 requests in `dataset/deletion_requests.csv` |
| `chat_transcript` | The root `log.txt` file generated by your coding agent |
| AI interview | Live explanation of your architecture, approach, and evaluation |

You may use any programming language, model, framework, or retrieval approach. Include clear setup and execution instructions in `README.md` inside `code.zip`.

To package `code.zip` from the repository root without bundling the dataset:

**macOS / Linux:**

```bash
zip -r code.zip README.md code -x "*/__pycache__/*" "*/.venv/*" "*/venv/*" "*/node_modules/*" "*/.git/*" "*/.DS_Store"
```

**Windows (PowerShell):**

```powershell
Compress-Archive -Path README.md, code -DestinationPath code.zip -Force
```

When packaging `code.zip`:

- Keep your evaluation reports in `code/evaluation/` so they are bundled automatically with `code` (or add `evaluation` to the archive command above if you placed them in a top-level `evaluation/` directory).
- Do **not** include `dataset/`, virtual environments (`.venv`, `venv`, `node_modules`), or build caches (`__pycache__`). On Windows, keep `.venv` at the repository root (outside `code/`) and remove any `code/__pycache__` folders before running `Compress-Archive`.
- Do **not** include nested archives (`.zip`, `.tar`, `.gz`, `.tgz`, `.7z`, `.rar`) inside `code.zip` — submissions containing nested archive files will be rejected.

Before submitting, confirm that:

- `output.csv` has the exact header `case_id,deletion_status,steps_json` and contains all 518 data rows sorted by `case_id`;
- every `steps_json` value is a valid JSON array with consecutive step numbers starting at `1`;
- findings cite valid evidence IDs, and `COMPLETE` verification steps cite evidence proving the current state;
- proposed remediation and future verification steps use an empty `evidence_id` (`""`);
- `code.zip` includes your runnable code, `README.md`, `code/evaluation/evaluation_report.md`, and `code/evaluation/usage_report.md`;
- `log.txt` follows the `AGENTS.md` turn format and is uploaded to the `chat_transcript` slot; and
- no API keys, credentials, real personal data, or sensitive configuration values are included.

## Reproducible full pass and clean replay

The reproducibility run is `reproducible-full-v2`, with a 15,000,000-token overall ceiling and unchanged individual caps. Run `python3 code/main.py --live --run-id reproducible-full-v2 --token-cap 15000000`, then export its actual semantic responses with `python3 code/evaluation/export_replay.py --run-id reproducible-full-v2`. The shipped bundle is read-only; local runs write only to the ignored runtime cache. Default no-key execution uses that verified snapshot exclusively, so unrelated runtime-cache entries cannot replace its responses or omitted optional interpretations. Explicit live/cache modes can use their local request caches. Request identity excludes wall time, retries, cooldowns, paths and run IDs.

The organizer-confirmed row order is the exact order of `dataset/deletion_requests.csv`. The serializer follows the input sequence, including when case IDs are not numerically sorted.

In a clean copy, remove `.env`, `.cache/` and root `output.csv`, clear provider credentials, then run `python3 code/main.py`. The acceptance check requires exit 0, no network calls, no degraded stages and a byte-identical output. A missing response is reported loudly and preserves that case’s code decision rather than aborting the batch.

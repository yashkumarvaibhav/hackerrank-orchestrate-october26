# HackerRank Orchestrate - October 2026

## Run the deletion-audit engine

Python 3.10+, SQLite JSON support, Poppler (`pdftotext` and `pdftoppm`) and Tesseract are required. The implementation uses Python's standard library; no dotenv or provider SDK dependency is installed.

```bash
python3 -m unittest discover -s code/tests -v
python3 code/main.py
python3 code/evaluation/main.py
```

Those commands run the deterministic baseline without network access. Before this change, relaxed sample accuracy was 90.62% for status, 37.50% for exact sequences and 91.71% for unordered step F1. The preserved measurements are in `code/evaluation/baseline_before_llm.json` and `baseline_before_llm.md`.

To run live inference, put `GROQ_API_KEY`, `MISTRAL_API_KEY`, `CEREBRAS_API_KEY` and `GEMINI_API_KEY` in the ignored root `.env`, or export them. The literal loader supports quoted values and optional `export`, preserves existing environment values, and never expands shell expressions or prints credentials.

```bash
python3 code/main.py --live --llm-config code/llm_config.example.json --run-id llm-final --token-cap 400000
python3 code/evaluation/main.py --live --llm-config code/llm_config.example.json --run-id llm-final --token-cap 400000
```

The full command writes root `output.csv`, exactly 518 rows in numeric case order, diagnostics and `code/evaluation/usage_report.md`. The sample command scores 32 public requests in both attribution modes and regenerates `code/evaluation/evaluation_report.md`. Expected answers are read only by the scorer, after engine initialization. No expected steps, hidden labels or organizer internals are used by prediction code or prompts.

Reuse the same run ID to resume. HTTP completions are atomically cached by provider, endpoint, model, role, full prompt, tool transcript, generation settings and input (including image bytes). Media reads each PNG and each rendered PDF page once for a successful cache key, globally rather than per case. Provider retries and deliberate prompt revisions are separate attempts. `--cache-only` replays the live pipeline and fails on missing completions. Use one process per cache/run directory; concurrent writers are unsupported. Caches and the append-only call ledger are in ignored `.cache/audit/`; do not package them.

The recorded 24 October run completed all 11 PNGs and seven PDF pages through the Ministral vision fallback after Gemini returned 503/timeouts. Successful Gemini inference remains unverified for this account; the pipeline and usage report expose the fallback and unreported error usage.

Role configuration is a JSON file; each ordered `provider:model` list supplies a primary and fallbacks. The example uses Gemini `gemini-3.8-flash` for media with Ministral vision fallback, Mistral `ministral-14b-latest` for intent, Groq `openai/gpt-oss-20b` for comparison, and Cerebras `gpt-oss-120b` for investigation with Groq `openai/gpt-oss-120b` fallback. All use OpenAI-compatible chat completions. Edit the role lists, per-provider TPM, retry count, timeout and optional `rates_per_million` in the config. Media fallbacks must support vision. Prompts are versioned by their actual contents in `code/prompts/*.md`.

HTTP 429, 5xx and transport errors retry with bounded exponential backoff (respecting numeric Retry-After), then fall back; repeated transient failure adds a ten-minute provider/model cooldown. Authentication and invalid-request failures stop visibly. Cached fallback completions are checked before retrying a failed primary. Groq defaults to the user's 8,000 TPM limit; a durable conservative reservation window includes input and maximum output. The CLI defaults to a 200,000-token cap; the recorded end-to-end run explicitly uses 400,000 to include conservative failed-attempt reservations. The cumulative `--token-cap` persists across resumes, reserving tokens before each request and settling against provider usage. An interrupted or failed request with unknown usage retains its reservation. Reaching the cap stops before publishing a new output; resume with the same ID and an explicitly larger cap if appropriate. Changing the run ID starts a fresh budget and still reuses content caches.

The call ledger records provider, requested model, role, timestamp, attempt ID, status, latency, input/output tokens and cache hit. It does not store prompts, credentials or response text. Raw responses are in the separate ignored response cache. Every HTTP attempt is recorded before sending so interrupted calls remain visible. Reports distinguish measured tokens from conservative unknown-use reservations. Actual cost is reported as $0 under the supplied free-tier assumption; account billing is not inspected. Paid-equivalent estimates use dated configurable prices and measured usage, including billed reasoning tokens, without claiming those amounts were charged.

## How live results reach the deterministic planner

1. `audit/live.py` sends actual base64 PNG images, rendering every PDF page locally first. Vision returns candidate identifiers, resource IDs, categories, states, dates and visible spans. Independent OCR/page text and `audit/semantic.py` check every candidate. Invented IDs, unsupported spans, conflicting identities, arbitrary timestamps, contradictory states and cross-system categories are rejected. A related resource reference gives ownership only; explicit compliant redaction/anonymization still needs structured field proof. Accepted observations and links enter `EvidenceIndex` with the participant `file_id` and page location.
2. Intent is classified in batches over all 398 unique public request texts, with short exact supporting quotes. Ministral and the independent comparison are both recorded. Missing or malformed classifications, model differences and regex disagreements route the corresponding cases to investigation, including requests initially classified as non-deletion.
3. Only flagged cases enter the investigator. It uses the existing bounded read-only identity, resource, search and policy tools through real OpenAI tool calls, preserving assistant call IDs and matching tool results. A maximum of six dispatches is enforced across seven model rounds. Intent-only flags use one identity lookup before the quoted authorization decision. A negative override that conflicts with explicit intake gets a focused deletion-scope review; both passes together use at most two lookups, within the six-call ceiling. Returned candidate facts are validated against participant sources and the case cutoff; accepted facts cause code to reconstruct state and replan. The model cannot choose final status, output steps, citations or policy operations.

All state observations require capture and observation at or before `audit_at`. Default `--attribution relaxed` retains the earlier user-authorized experiment permitting later ownership links; strict mode time-filters ownership too. This exception never relaxes state or citations. Workflow timing remains an explicit ownership inference, with ambiguities retained in diagnostics. Status depends on observed policy violations, with a no-verification guard. Missing participant-visible resource IDs are never reconstructed from numeric suffixes.

Modules under `code/audit/` retain the deterministic loaders, identity history, SQL/JSON/log adapters, cutoff reconstruction, policy, workflow inference, planner, serializer and read-only tools. `providers.py` handles transport/budget/accounting; `live.py` handles model orchestration; `semantic.py` owns source validation. Unit tests mock HTTP and require no keys. Source and test code are the only maintained inputs; dataset files are untouched.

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

Run the starter Python entry point with:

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

The final file must contain 518 data rows sorted by `case_id` (plus the header row). The grader parses `steps_json` as JSON, so object-key order and whitespace do not matter; array order does. Order findings, remediation, and verification in that phase order. Within a phase, follow the operation order in the problem statement, then sort by `system_id` and `resource_id`.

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

# Usage report — baseline plus data fixes

The current output is a complete 518-case pass of logical run `data-fixes-20261025` after the legal-service and escaped-log fixes. Existing responses were replayed; changed request hashes used live calls. No output rows or model decisions are hardcoded. Sample verification uses the same ledger under sample scope.

## New live refresh only

- Live HTTP attempts: 62 (including failures); cache hits: 5139.
- Input tokens: 236,013; output tokens, including billed reasoning: 9,989; measured total: 246,002.
- Average measured tokens per evaluation request (logical run ÷ 518): 474.91.
- Estimated paid equivalent: $0.055841 total; $0.00010780 per evaluation request.
- Actual API cost: assumed $0 under the existing user-supplied free-tier assumption; not billing-verified.
- Unknown-usage attempts: 0; conservative budget charge: 246,002/3,000,000 tokens. Unknown attempts retain reservations and are excluded from measured tokens.

Per provider/model for this refresh:

- `cerebras/gpt-oss-120b`: 12 live attempts (12 successes, 0 errors), 549 replays; input 38,947, output 1,638, total 40,585 measured tokens; estimated paid equivalent $0.014860.
- `gemini/gemini-3.1-flash-lite`: 0 live attempts (0 successes, 0 errors), 30 replays; input 0, output 0, total 0 measured tokens; estimated paid equivalent $0.000000.
- `groq/openai/gpt-oss-120b`: 2 live attempts (2 successes, 0 errors), 11 replays; input 8,301, output 782, total 9,083 measured tokens; estimated paid equivalent $0.001714.
- `groq/openai/gpt-oss-20b`: 0 live attempts (0 successes, 0 errors), 68 replays; input 0, output 0, total 0 measured tokens; estimated paid equivalent $0.000000.
- `mistral/ministral-14b-latest`: 48 live attempts (48 successes, 0 errors), 4481 replays; input 188,765, output 7,569, total 196,334 measured tokens; estimated paid equivalent $0.039267.

Scopes of the new run:

- `full`: 62 HTTP attempts, 4838 replays; input 236,013, output 9,989; estimated paid equivalent $0.055841.
- `sample`: 0 HTTP attempts, 301 replays; input 0, output 0; estimated paid equivalent $0.000000.

## Historical baseline and cumulative consumption

Historical logical run `reproducible-full-v2` consumed 2,682 HTTP attempts and 9,139,981 measured tokens (8,839,082 input, 300,899 output); estimated paid equivalent $2.013057. These are the previously reported development/candidate/final/sample totals, preserved rather than replaced with the marginal refresh cost.

Cumulative across those two logical runs: 2,744 HTTP attempts; 9,075,095 input + 310,888 output = 9,385,983 measured tokens; estimated paid equivalent $2.068898, or $0.00399401 per evaluation request. Actual cost remains a $0 free-tier assumption, not billing verification.

Cumulative per provider/model:

- `cerebras/gpt-oss-120b`: 313 live attempts (312 successes, 1 errors), 917 replays; input 1,107,452, output 47,699, total 1,155,151 measured tokens; estimated paid equivalent $0.423382.
- `gemini/gemini-3.1-flash-lite`: 0 live attempts (0 successes, 0 errors), 105 replays; input 0, output 0, total 0 measured tokens; estimated paid equivalent $0.000000.
- `groq/openai/gpt-oss-120b`: 18 live attempts (7 successes, 11 errors), 17 replays; input 25,482, output 1,559, total 27,041 measured tokens; estimated paid equivalent $0.004758.
- `groq/openai/gpt-oss-20b`: 0 live attempts (0 successes, 0 errors), 238 replays; input 0, output 0, total 0 measured tokens; estimated paid equivalent $0.000000.
- `mistral/ministral-14b-latest`: 2413 live attempts (2409 successes, 4 errors), 7218 replays; input 7,942,161, output 261,630, total 8,203,791 measured tokens; estimated paid equivalent $1.640758.

## Replay and accounting

The new bundle contains 2,743 response/control records: 2,450 for full-run requests and 293 additional sample requests. Keyless replay makes zero fresh model calls and spends zero new inference tokens. Cached response token metadata is never counted as newly billed usage.

The first full pass paused at a conservative scope guard after making the new calls. Read-only inspection showed two additional changes were pre-existing future-retention checks activated by the same legal category fix. The final full pass reused those exact pinned responses; no unrelated changes were accepted. The ledger totals include both passes rather than hiding the initial refresh consumption. The historical baseline reused media/intent/comparison responses from earlier development ledgers. Those older ledgers measured 433,051 tokens across prompt revisions (330,570 input and 102,481 output); they remain outside the cumulative two-run totals above, as in the previous report. Local OCR/PDF extraction has no API token cost.

Price assumptions are the dated estimates configured in ProviderClient, unchanged from 24 October 2026. They are USD per million input/output tokens, not verified charges.

- `cerebras:gpt-oss-120b`: $0.35 / $0.75.
- `gemini:gemini-3.1-flash-lite`: $0.25 / $1.5.
- `gemini:gemini-3.8-flash`: $0.75 / $3.75.
- `groq:openai/gpt-oss-120b`: $0.15 / $0.6.
- `groq:openai/gpt-oss-20b`: $0.075 / $0.3.
- `mistral:ministral-14b-latest`: $0.2 / $0.2.

Ledger: `.cache/data-fixes/runtime/runs/data-fixes-20261025/calls.jsonl`. It contains call metadata, measured usage, reservations and cache identities, without prompts, response text, credentials or headers. Unknown/failed attempts are not assigned invented token usage.

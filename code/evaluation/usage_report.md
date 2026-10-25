# Usage report — account ownership refresh

The current output comes from the complete 518-case pass of logical run `account-outcome-20261025`. The prior response bundle is reused; only changed semantic request hashes use live calls. All caps are unchanged: overall 3,000,000, reviewer role 4,000,000, reviewer per case/mode 45,000, alias 12,000, reviewer output 600, investigator output 1,500, one reviewer lookup and six combined investigator dispatches.

## New live refresh

- Live HTTP attempts: 386 (including failures); cache hits: 2440.
- Input tokens: 1,336,596; output tokens, including billed reasoning: 51,951; measured total: 1,388,547.
- Average measured tokens per evaluation request (logical run divided by 518): 2680.59.
- Estimated paid equivalent: $0.316628 total; $0.00061125 per evaluation request.
- Actual API cost: assumed $0 under the existing user-supplied free-tier assumption; not billing-verified.
- Unknown-usage attempts: 2; conservative budget charge: 1,422,525/3,000,000 tokens. Unknown attempts retain reservations and are excluded from measured totals.

Per provider/model:

- `cerebras/gpt-oss-120b`: 63 live attempts (63 successes, 0 errors), 266 replays; input 233,998, output 8,972, total 242,970 measured tokens; estimated paid equivalent $0.088628.
- `gemini/gemini-3.1-flash-lite`: 0 live attempts (0 successes, 0 errors), 15 replays; input 0, output 0, total 0 measured tokens; estimated paid equivalent $0.000000.
- `groq/openai/gpt-oss-120b`: 12 live attempts (10 successes, 2 errors), 7 replays; input 36,904, output 1,824, total 38,728 measured tokens; estimated paid equivalent $0.006630.
- `groq/openai/gpt-oss-20b`: 0 live attempts (0 successes, 0 errors), 34 replays; input 0, output 0, total 0 measured tokens; estimated paid equivalent $0.000000.
- `mistral/ministral-14b-latest`: 311 live attempts (311 successes, 0 errors), 2118 replays; input 1,065,694, output 41,155, total 1,106,849 measured tokens; estimated paid equivalent $0.221370.

Scopes:

- `full`: 338 HTTP attempts, 2181 replays; input 1,167,931, output 45,628; estimated paid equivalent $0.277481.
- `sample`: 48 HTTP attempts, 259 replays; input 168,665, output 6,323; estimated paid equivalent $0.039147.

## Historical and cumulative consumption

Historical `reproducible-full-v2`: 2,682 HTTP attempts, 8,839,082 input + 300,899 output = 9,139,981 measured tokens; paid equivalent $2.013057.
Historical `data-fixes-20261025`: 62 HTTP attempts, 236,013 input + 9,989 output = 246,002 measured tokens; paid equivalent $0.055841.

Cumulative across these three logical runs: 3,130 HTTP attempts; 10,411,691 input + 362,839 output = 10,774,530 measured tokens (20800.25 per evaluation request); paid equivalent $2.385526 total, $0.00460526 per request. Actual cost remains an unverified $0 free-tier assumption.

Cumulative per provider/model:

- `cerebras/gpt-oss-120b`: 376 live attempts (375 successes, 1 errors), 1183 replays; input 1,341,450, output 56,671, total 1,398,121 measured tokens; estimated paid equivalent $0.512011.
- `gemini/gemini-3.1-flash-lite`: 0 live attempts (0 successes, 0 errors), 120 replays; input 0, output 0, total 0 measured tokens; estimated paid equivalent $0.000000.
- `groq/openai/gpt-oss-120b`: 30 live attempts (17 successes, 13 errors), 24 replays; input 62,386, output 3,383, total 65,769 measured tokens; estimated paid equivalent $0.011388.
- `groq/openai/gpt-oss-20b`: 0 live attempts (0 successes, 0 errors), 272 replays; input 0, output 0, total 0 measured tokens; estimated paid equivalent $0.000000.
- `mistral/ministral-14b-latest`: 2724 live attempts (2720 successes, 4 errors), 9336 replays; input 9,007,855, output 302,785, total 9,310,640 measured tokens; estimated paid equivalent $1.862128.

## Replay and accounting

The bundle contains 2,816 actual response/control records: 2,517 for full-run requests and 299 additional sample requests. Keyless replay makes zero fresh model calls and spends zero new inference tokens. Cached response token metadata is never counted as newly billed usage.

Earlier development ledgers measured 433,051 tokens (330,570 input and 102,481 output), outside the three-run totals above, as previously reported. Local OCR/PDF extraction has no API token cost. Prices are unchanged dated estimates configured on 24 October 2026, not verified charges.

- `cerebras:gpt-oss-120b`: $0.35 / $0.75 per million input/output tokens.
- `gemini:gemini-3.1-flash-lite`: $0.25 / $1.5 per million input/output tokens.
- `gemini:gemini-3.8-flash`: $0.75 / $3.75 per million input/output tokens.
- `groq:openai/gpt-oss-120b`: $0.15 / $0.6 per million input/output tokens.
- `groq:openai/gpt-oss-20b`: $0.075 / $0.3 per million input/output tokens.
- `mistral:ministral-14b-latest`: $0.2 / $0.2 per million input/output tokens.

Ledger: `.cache/account-outcome/runtime/runs/account-outcome-20261025/calls.jsonl`. It records metadata, measured usage, reservations and cache identities without credentials, headers, prompts or response text.

# Full-dataset model usage

Logical resumable run: `reproducible-full-v2`; 518 evaluation requests.

This logical run includes global media extraction, classification of all unique public request texts, the comparison, and flagged-case investigation. Development retries, prompt revisions, interrupted attempts and the Gemini availability recheck are included in the totals rather than hidden. Sample evaluation reuses the same cache and run ledger. Each HTTP attempt and cache hit is recorded separately; cache hits have zero new tokens. Errors without provider usage retain a conservative token reservation, and are excluded from measured token totals.

- Real HTTP attempts: 2682; cache hits: 3356.
- Measured input tokens: 8839082; output tokens (including billed reasoning): 300899.
- Total tokens: 9139981; average per evaluation request: 17644.75.
- Actual API cost: $0 (user-supplied free-tier assumption; no billing API verification).
- Estimated paid equivalent: $2.013057; per request: $0.00388621.
- Budget charged, including unknown attempts: 9398295/15000000 tokens.
- Calls with unreported usage: 16.

## Per-model measured totals

- **gemini/gemini-3.1-flash-lite**: 0 attempts, 0 successes, 0 errors, 75 cache hits; input 0, output 0, total 0; actual $0; estimated paid equivalent $0.000000.
- **mistral/ministral-14b-latest**: 2365 attempts, 2361 successes, 4 errors, 2737 cache hits; input 7753396, output 254061, total 8007457; actual $0; estimated paid equivalent $1.601491.
- **groq/openai/gpt-oss-20b**: 0 attempts, 0 successes, 0 errors, 170 cache hits; input 0, output 0, total 0; actual $0; estimated paid equivalent $0.000000.
- **cerebras/gpt-oss-120b**: 301 attempts, 300 successes, 1 errors, 368 cache hits; input 1068505, output 46061, total 1114566; actual $0; estimated paid equivalent $0.408523.
- **groq/openai/gpt-oss-120b**: 16 attempts, 5 successes, 11 errors, 6 cache hits; input 17181, output 777, total 17958; actual $0; estimated paid equivalent $0.003043.

## Full run and evaluation scope

- **sample**: 294 HTTP attempts, 833 cache hits, input 943882, output 34922, paid equivalent $0.228315.
- **full**: 2388 HTTP attempts, 2523 cache hits, input 7895200, output 265977, paid equivalent $1.784743.
- Full-stage measured tokens per evaluation request: 15755.17; full-stage paid equivalent per request: $0.00344545.

## Production media readers

- **gemini-3.1-flash-lite**: 4 pdf_text units, 11 png units.

Model totals above also include controlled diagnostic requests. A successful 3.8 text probe does not establish successful 3.8 image inference; see accuracy_report.md for the PNG/native/JSON-mode controls.

## Enforced budget stops and explicit resumes

- Cap 1562719 stopped at charged usage 1561921 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.

## Per-provider measured totals

- **gemini**: 0 attempts, 0 successes, 0 errors; input 0, output 0; gross reserved 0; unsettled reservations 0; charged 0; estimated paid equivalent $0.000000.
- **mistral**: 2365 attempts, 2361 successes, 4 errors; input 7753396, output 254061; gross reserved 34951906; unsettled reservations 57030; charged 8064487; estimated paid equivalent $1.601491.
- **groq**: 16 attempts, 5 successes, 11 errors; input 17181, output 777; gross reserved 263568; unsettled reservations 182498; charged 200456; estimated paid equivalent $0.003043.
- **cerebras**: 301 attempts, 300 successes, 1 errors; input 1068505, output 46061; gross reserved 5057499; unsettled reservations 18786; charged 1133352; estimated paid equivalent $0.408523.

Gross reservations sum conservative bounds before HTTP attempts; successful calls settle to measured usage. Charged tokens are settled successful usage plus unsettled reservations. These are distinct from measured tokens and API cost. Cooldown waits make no HTTP call and reserve no tokens.

## Price assumptions

USD per million input/output tokens, configured as estimates on 24 October 2026. These are estimates, configurable in the role config; they do not assert a charge.

- `gemini:gemini-3.8-flash`: $0.75 / $3.75.
- `mistral:ministral-14b-latest`: $0.2 / $0.2.
- `groq:openai/gpt-oss-20b`: $0.075 / $0.3.
- `groq:openai/gpt-oss-120b`: $0.15 / $0.6.
- `cerebras:gpt-oss-120b`: $0.35 / $0.75.
- `gemini:gemini-3.1-flash-lite`: $0.25 / $1.5.

Sources: [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing), [Ministral 14B](https://docs.mistral.ai/models/ministral-3-14b-25-12), [Groq models](https://console.groq.com/docs/models), [Cerebras pricing](https://www.cerebras.ai/pricing).

The ignored `.cache/audit/runs/<run-id>/calls.jsonl` ledger contains no prompts, image bytes, headers, credentials, or response text. Failed HTTP attempts may have unknown token usage; paid-equivalent totals cover measured tokens only.

## Resumed full-dataset run including interrupted attempts

- All stages: 13 attempts, 2438 replays, input 40571, output 2606, total 43177; average 83.35 tokens/request; paid equivalent $0.008635, $0.00001667/request.
- Plan reviewer: 0 attempts, 1016 replays, input 0, output 0, total 0; average 0.00 tokens/request; paid equivalent $0.000000, $0.00000000/request.
- Investigator: 13 attempts, 1339 replays, input 40571, output 2606, total 43177; average 83.35 tokens/request; paid equivalent $0.008635, $0.00001667/request.
- cerebras/gpt-oss-120b: 0 attempts; input 0; output 0; total 0; paid equivalent $0.000000.
- gemini/gemini-3.1-flash-lite: 0 attempts; input 0; output 0; total 0; paid equivalent $0.000000.
- groq/openai/gpt-oss-120b: 1 attempts; input 0; output 0; total 0; paid equivalent $0.000000.
- groq/openai/gpt-oss-20b: 0 attempts; input 0; output 0; total 0; paid equivalent $0.000000.
- mistral/ministral-14b-latest: 12 attempts; input 40571; output 2606; total 43177; paid equivalent $0.008635.

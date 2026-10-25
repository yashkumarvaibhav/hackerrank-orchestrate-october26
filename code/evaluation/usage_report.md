# Full-dataset model usage

Logical resumable run: `reviewer-contract-v1`; 518 evaluation requests.

This logical run includes global media extraction, classification of all unique public request texts, the comparison, and flagged-case investigation. Development retries, prompt revisions, interrupted attempts and the Gemini availability recheck are included in the totals rather than hidden. Sample evaluation reuses the same cache and run ledger. Each HTTP attempt and cache hit is recorded separately; cache hits have zero new tokens. Errors without provider usage retain a conservative token reservation, and are excluded from measured token totals.

- Real HTTP attempts: 2335; cache hits: 2832.
- Measured input tokens: 7298165; output tokens (including billed reasoning): 267803.
- Total tokens: 7565968; average per evaluation request: 14606.12.
- Actual API cost: $0 (user-supplied free-tier assumption; no billing API verification).
- Estimated paid equivalent: $1.775394; per request: $0.00342740.
- Budget charged, including unknown attempts: 8349115/15000000 tokens.
- Calls with unreported usage: 45.

## Per-model measured totals

- **gemini/gemini-3.1-flash-lite**: 0 attempts, 0 successes, 0 errors, 210 cache hits; input 0, output 0, total 0; actual $0; estimated paid equivalent $0.000000.
- **mistral/ministral-14b-latest**: 1825 attempts, 1811 successes, 14 errors, 1562 cache hits; input 5607458, output 190605, total 5798063; actual $0; estimated paid equivalent $1.159613.
- **groq/openai/gpt-oss-20b**: 0 attempts, 0 successes, 0 errors, 476 cache hits; input 0, output 0, total 0; actual $0; estimated paid equivalent $0.000000.
- **cerebras/gpt-oss-120b**: 443 attempts, 436 successes, 7 errors, 520 cache hits; input 1528009, output 68368, total 1596377; actual $0; estimated paid equivalent $0.586079.
- **groq/openai/gpt-oss-120b**: 67 attempts, 43 successes, 24 errors, 64 cache hits; input 162698, output 8830, total 171528; actual $0; estimated paid equivalent $0.029703.

## Full run and evaluation scope

- **sample-final**: 242 HTTP attempts, 896 cache hits, input 693069, output 33992, paid equivalent $0.203356.
- **quota-probe**: 1 HTTP attempts, 0 cache hits, input 100, output 24, paid equivalent $0.000053.
- **full**: 2088 HTTP attempts, 1442 cache hits, input 6600389, output 233706, paid equivalent $1.571048.
- **fallback-probe**: 4 HTTP attempts, 174 cache hits, input 4607, output 81, paid equivalent $0.000938.
- **sample**: 0 HTTP attempts, 320 cache hits, input 0, output 0, paid equivalent $0.000000.
- Full-stage measured tokens per evaluation request: 13193.23; full-stage paid equivalent per request: $0.00303291.

## Production media readers

- **gemini-3.1-flash-lite**: 4 pdf_text units, 11 png units.

Model totals above also include controlled diagnostic requests. A successful 3.8 text probe does not establish successful 3.8 image inference; see accuracy_report.md for the PNG/native/JSON-mode controls.

## Enforced budget stops and explicit resumes

- Cap 1378965 stopped at charged usage 1371703 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 1419555 stopped at charged usage 1412293 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 1421766 stopped at charged usage 1414504 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 1499645 stopped at charged usage 1492383 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 1548435 stopped at charged usage 1541173 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 1548435 stopped at charged usage 1541173 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 1655504 stopped at charged usage 1648242 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 2313159 stopped at charged usage 2305897 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 2894000 stopped at charged usage 2886738 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 2955437 stopped at charged usage 2948175 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 3051045 stopped at charged usage 3043783 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 3256065 stopped at charged usage 3248803 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 3256065 stopped at charged usage 3248803 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 3256065 stopped at charged usage 3248803 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 3266934 stopped at charged usage 3259672 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 3272412 stopped at charged usage 3265150 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 3272412 stopped at charged usage 3265150 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 3272412 stopped at charged usage 3265150 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 3611118 stopped at charged usage 3603856 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 3633186 stopped at charged usage 3625924 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 3671142 stopped at charged usage 3663880 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 3676150 stopped at charged usage 3668888 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 3705321 stopped at charged usage 3698059 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 3710608 stopped at charged usage 3703346 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 3733093 stopped at charged usage 3725831 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 4146467 stopped at charged usage 4139205 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 4621031 stopped at charged usage 4613769 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 4630385 stopped at charged usage 4623123 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 4668874 stopped at charged usage 4661612 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 4675378 stopped at charged usage 4668116 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 5469549 stopped at charged usage 5462287 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 5899588 stopped at charged usage 5892326 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 5977009 stopped at charged usage 5969747 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 6150261 stopped at charged usage 6142999 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 6608818 stopped at charged usage 6601556 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 6630680 stopped at charged usage 6623418 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 6731838 stopped at charged usage 6724576 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 6735290 stopped at charged usage 6728028 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 6738724 stopped at charged usage 6731462 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 6742206 stopped at charged usage 6734944 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 7001777 stopped at charged usage 6994515 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 7833477 stopped at charged usage 7826215 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 7888782 stopped at charged usage 7881520 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 7893989 stopped at charged usage 7886727 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 7957011 stopped at charged usage 7949749 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 7979208 stopped at charged usage 7971946 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 8005552 stopped at charged usage 7998290 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 8010792 stopped at charged usage 8003530 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 8030620 stopped at charged usage 8023358 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 8278794 stopped at charged usage 8271532 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 8284360 stopped at charged usage 8277098 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 8323473 stopped at charged usage 8316211 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 8345362 stopped at charged usage 8338100 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 8350910 stopped at charged usage 8343648 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.
- Cap 8356377 stopped at charged usage 8349115 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 15000000 tokens. Cache hits require no new reservation.

## Per-provider measured totals

- **gemini**: 0 attempts, 0 successes, 0 errors; input 0, output 0; gross reserved 0; unsettled reservations 0; charged 0; estimated paid equivalent $0.000000.
- **mistral**: 1825 attempts, 1811 successes, 14 errors; input 5607458, output 190605; gross reserved 25328446; unsettled reservations 211435; charged 6009498; estimated paid equivalent $1.159613.
- **groq**: 67 attempts, 43 successes, 24 errors; input 162698, output 8830; gross reserved 1190472; unsettled reservations 446230; charged 617758; estimated paid equivalent $0.029703.
- **cerebras**: 443 attempts, 436 successes, 7 errors; input 1528009, output 68368; gross reserved 7248922; unsettled reservations 125482; charged 1721859; estimated paid equivalent $0.586079.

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

- All stages: 2088 attempts, 1442 replays, input 6600389, output 233706, total 6834095; average 13193.23 tokens/request; paid equivalent $1.571048, $0.00303291/request.
- Plan reviewer: 1023 attempts, 461 replays, input 2515151, output 118591, total 2633742; average 5084.44 tokens/request; paid equivalent $0.544469, $0.00105110/request.
- Investigator: 1065 attempts, 400 replays, input 4085238, output 115115, total 4200353; average 8108.79 tokens/request; paid equivalent $1.026578, $0.00198181/request.
- cerebras/gpt-oss-120b: 343 attempts; input 1180959; output 53016; total 1233975; paid equivalent $0.453098.
- gemini/gemini-3.1-flash-lite: 0 attempts; input 0; output 0; total 0; paid equivalent $0.000000.
- groq/openai/gpt-oss-120b: 34 attempts; input 72865; output 3923; total 76788; paid equivalent $0.013284.
- groq/openai/gpt-oss-20b: 0 attempts; input 0; output 0; total 0; paid equivalent $0.000000.
- mistral/ministral-14b-latest: 1711 attempts; input 5346565; output 176767; total 5523332; paid equivalent $1.104666.

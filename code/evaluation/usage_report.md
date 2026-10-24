# Full-dataset model usage

Logical resumable run: `llm-final`; 518 evaluation requests.

This logical run includes global media extraction, classification of all unique public request texts, the comparison, and flagged-case investigation. Development retries, prompt revisions, interrupted attempts and the Gemini availability recheck are included in the totals rather than hidden. Sample evaluation reuses the same cache and run ledger. Each HTTP attempt and cache hit is recorded separately; cache hits have zero new tokens. Errors without provider usage retain a conservative token reservation, and are excluded from measured token totals.

- Real HTTP attempts: 180; cache hits: 1270.
- Measured input tokens: 184238; output tokens (including billed reasoning): 47647.
- Total tokens: 231885; average per evaluation request: 447.65.
- Actual API cost: $0 (user-supplied free-tier assumption; no billing API verification).
- Estimated paid equivalent: $0.057832; per request: $0.00011165.
- Budget charged, including unknown attempts: 397335/400000 tokens.
- Calls with unreported usage: 20.

## Per-model measured totals

- **gemini/gemini-3.8-flash**: 7 attempts, 0 successes, 7 errors, 0 cache hits; input 0, output 0, total 0; actual $0; estimated paid equivalent $0.000000.
- **mistral/ministral-14b-latest**: 58 attempts, 57 successes, 1 errors, 639 cache hits; input 90686, output 28059, total 118745; actual $0; estimated paid equivalent $0.023749.
- **groq/openai/gpt-oss-20b**: 35 attempts, 34 successes, 1 errors, 333 cache hits; input 26595, output 13416, total 40011; actual $0; estimated paid equivalent $0.006019.
- **cerebras/gpt-oss-120b**: 80 attempts, 69 successes, 11 errors, 298 cache hits; input 66957, output 6172, total 73129; actual $0; estimated paid equivalent $0.028064.

## Full run and evaluation scope

- **full**: 137 HTTP attempts, 540 cache hits, input 151861, output 45126, paid equivalent $0.044610.
- **inspection**: 0 HTTP attempts, 41 cache hits, input 0, output 0, paid equivalent $0.000000.
- **media-primary-recheck**: 2 HTTP attempts, 0 cache hits, input 0, output 0, paid equivalent $0.000000.
- **media-ablation**: 0 HTTP attempts, 36 cache hits, input 0, output 0, paid equivalent $0.000000.
- **sample**: 41 HTTP attempts, 653 cache hits, input 32377, output 2521, paid equivalent $0.013223.
- Full-stage measured tokens per evaluation request: 380.28; full-stage paid equivalent per request: $0.00008612.

Gemini produced no successful media responses in this run (503/timeouts). Successful page reads used the configured Ministral vision fallback. Gemini token usage is unreported, not proven zero; unknown attempts remain reserved in the budget. This run does not validate successful Gemini vision inference.

## Enforced budget stops and explicit resumes

- Cap 300000 stopped at charged usage 295198 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 400000 tokens. Cache hits require no new reservation.
- Cap 400000 stopped at charged usage 397335 before the next reservation. The logical run resumed with cached completions; the current explicit ceiling is 400000 tokens. Cache hits require no new reservation.

## Per-provider measured totals

- **gemini**: 7 attempts, 0 successes, 7 errors; input 0, output 0; estimated paid equivalent $0.000000.
- **mistral**: 58 attempts, 57 successes, 1 errors; input 90686, output 28059; estimated paid equivalent $0.023749.
- **groq**: 35 attempts, 34 successes, 1 errors; input 26595, output 13416; estimated paid equivalent $0.006019.
- **cerebras**: 80 attempts, 69 successes, 11 errors; input 66957, output 6172; estimated paid equivalent $0.028064.

## Price assumptions

USD per million input/output tokens, configured as estimates on 24 October 2026. These are estimates, configurable in the role config; they do not assert a charge.

- `gemini:gemini-3.8-flash`: $0.75 / $3.75.
- `mistral:ministral-14b-latest`: $0.2 / $0.2.
- `groq:openai/gpt-oss-20b`: $0.075 / $0.3.
- `groq:openai/gpt-oss-120b`: $0.15 / $0.6.
- `cerebras:gpt-oss-120b`: $0.35 / $0.75.

Sources: [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing), [Ministral 14B](https://docs.mistral.ai/models/ministral-3-14b-25-12), [Groq models](https://console.groq.com/docs/models), [Cerebras pricing](https://www.cerebras.ai/pricing).

The ignored `.cache/audit/runs/<run-id>/calls.jsonl` ledger contains no prompts, image bytes, headers, credentials, or response text. Failed HTTP attempts may have unknown token usage; paid-equivalent totals cover measured tokens only.

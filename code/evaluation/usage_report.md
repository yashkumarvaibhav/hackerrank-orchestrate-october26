# Full-dataset model usage

Logical resumable run: `audit-agent`; 518 evaluation requests.

This logical run includes global media extraction, classification of all unique public request texts, the comparison, and flagged-case investigation. Development retries, prompt revisions, interrupted attempts and the Gemini availability recheck are included in the totals rather than hidden. Sample evaluation reuses the same cache and run ledger. Each HTTP attempt and cache hit is recorded separately; cache hits have zero new tokens. Errors without provider usage retain a conservative token reservation, and are excluded from measured token totals.

- Real HTTP attempts: 65; cache hits: 4426.
- Measured input tokens: 61574; output tokens (including billed reasoning): 15326.
- Total tokens: 76900; average per evaluation request: 148.46.
- Actual API cost: $0 (user-supplied free-tier assumption; no billing API verification).
- Estimated paid equivalent: $0.037447; per request: $0.00007229.
- Budget charged, including unknown attempts: 128013/200000 tokens.
- Calls with unreported usage: 8.

## Per-model measured totals

- **gemini/gemini-3.8-flash**: 5 attempts, 1 successes, 4 errors, 0 cache hits; input 8, output 93, total 101; actual $0; estimated paid equivalent $0.000355.
- **gemini/gemini-3.1-flash-lite**: 28 attempts, 28 successes, 0 errors, 555 cache hits; input 39700, output 10786, total 50486; actual $0; estimated paid equivalent $0.026104.
- **mistral/ministral-14b-latest**: 0 attempts, 0 successes, 0 errors, 1292 cache hits; input 0, output 0, total 0; actual $0; estimated paid equivalent $0.000000.
- **groq/openai/gpt-oss-20b**: 0 attempts, 0 successes, 0 errors, 1292 cache hits; input 0, output 0, total 0; actual $0; estimated paid equivalent $0.000000.
- **cerebras/gpt-oss-120b**: 32 attempts, 28 successes, 4 errors, 1287 cache hits; input 21866, output 4447, total 26313; actual $0; estimated paid equivalent $0.010988.

## Full run and evaluation scope

- **media-diagnostic**: 5 HTTP attempts, 0 cache hits, input 2180, output 463, paid equivalent $0.001453.
- **full**: 52 HTTP attempts, 1883 cache hits, input 53057, output 13845, paid equivalent $0.033013.
- **inspect-media**: 0 HTTP attempts, 11 cache hits, input 0, output 0, paid equivalent $0.000000.
- **sample**: 8 HTTP attempts, 2532 cache hits, input 6337, output 1018, paid equivalent $0.002981.
- Full-stage measured tokens per evaluation request: 129.15; full-stage paid equivalent per request: $0.00006373.

## Production media readers

- **gemini-3.1-flash-lite**: 4 pdf_text units, 11 png units.

Model totals above also include controlled diagnostic requests. A successful 3.8 text probe does not establish successful 3.8 image inference; see accuracy_report.md for the PNG/native/JSON-mode controls.

## Per-provider measured totals

- **gemini**: 33 attempts, 29 successes, 4 errors; input 39708, output 10879; estimated paid equivalent $0.026459.
- **mistral**: 0 attempts, 0 successes, 0 errors; input 0, output 0; estimated paid equivalent $0.000000.
- **groq**: 0 attempts, 0 successes, 0 errors; input 0, output 0; estimated paid equivalent $0.000000.
- **cerebras**: 32 attempts, 28 successes, 4 errors; input 21866, output 4447; estimated paid equivalent $0.010988.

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

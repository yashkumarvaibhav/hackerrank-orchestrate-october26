# Usage report — final run `reproducible-full-v2`

The submitted `output.csv` (518 evaluation requests) comes from the live logical run `reproducible-full-v2`, executed with `python3 code/main.py --live --run-id reproducible-full-v2 --token-cap 15000000`. Every number below is read from that run's append-only call ledger (one line per HTTP attempt and per cache hit). Cache hits cost zero new tokens.

## Headline

| Measure | Value |
| --- | --- |
| Live HTTP calls | 2,682 (2,666 succeeded, 16 failed with unreported usage) |
| Cache hits (replayed responses, 0 new tokens) | 3,356 |
| Input tokens | 8,839,082 |
| Output tokens (including billed reasoning) | 300,899 |
| **Total measured tokens** | **9,139,981** |
| Average tokens per request (÷ 518) | 17,644.75 |
| Average live HTTP calls per request | 5.18 |
| **Actual API cost** | **$0** (free tiers; user-supplied assumption, not verified against any billing API) |
| Paid-equivalent estimate, total | $2.0131 |
| Paid-equivalent estimate, per request | $0.003886 |
| Budget charged (settled usage plus unsettled reservations of failed attempts) | 9,398,295 / 15,000,000 tokens |

The token total covers the whole logical run, including the preliminary and candidate passes that preceded the final pass, so it is the real consumption behind the submitted answers rather than the marginal cost of the last pass alone.

## Per provider and model

| Provider / model | Live calls | OK | Failed | Cache hits | Input tokens | Output tokens | Total tokens | Paid-equivalent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| mistral/ministral-14b-latest | 2,365 | 2,361 | 4 | 2,737 | 7,753,396 | 254,061 | 8,007,457 | $1.6015 |
| cerebras/gpt-oss-120b | 301 | 300 | 1 | 368 | 1,068,505 | 46,061 | 1,114,566 | $0.4085 |
| groq/openai/gpt-oss-120b | 16 | 5 | 11 | 6 | 17,181 | 777 | 17,958 | $0.0030 |
| gemini/gemini-3.1-flash-lite | 0 | 0 | 0 | 75 | 0 | 0 | 0 | $0.0000 |
| groq/openai/gpt-oss-20b | 0 | 0 | 0 | 170 | 0 | 0 | 0 | $0.0000 |
| **All models** | **2,682** | **2,666** | **16** | **3,356** | **8,839,082** | **300,899** | **9,139,981** | **$2.0131** |

Per provider: mistral 8,007,457 tokens; cerebras 1,114,566 tokens; groq 17,958 tokens; gemini 0 tokens.

## Per role

| Role | Live calls | Input tokens | Output tokens | Total tokens | Per request |
| --- | ---: | ---: | ---: | ---: | ---: |
| investigator | 1,536 | 6,004,740 | 145,205 | 6,149,945 | 11,872.5 |
| reviewer | 1,146 | 2,834,342 | 155,694 | 2,990,036 | 5,772.3 |

## Per phase of the run

| Phase | Live calls | Cache hits | Input tokens | Output tokens | Total tokens | Paid-equivalent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Preliminary sample evaluation | 294 | 449 | 943,882 | 34,922 | 978,804 | $0.2283 |
| Candidate full pass (before the consent-validation fix) | 2,375 | 85 | 7,854,629 | 263,371 | 8,118,000 | $1.7761 |
| Final complete pass that produced `output.csv` (cache hits include 384 from final sample scoring) | 13 | 2,822 | 40,571 | 2,606 | 43,177 | $0.0086 |

The final pass replayed almost everything from the pinned response cache. It made only 13 new calls, all in the investigator role (12 Mistral calls and one failed Groq attempt).

## Not in the ledger above

- Media extraction (Gemini 3.1 Flash-Lite over 11 PNG and 4 PDF-text units), intent classification (Ministral 14B) and the cross-check (Groq gpt-oss-20b) were answered from pinned responses recorded in earlier development rounds under other run IDs. Here they appear only as cache hits. Across all prompt revisions, the earlier ledgers measured 433,051 tokens (input 330,570, output 102,481) for these three roles, which bounds what the pinned responses cost; that usage is not included in the totals above.
- Local PDF text extraction and OCR run on the machine and have no API cost.

## No-key replay

`python3 code/main.py` without provider keys serves every model response from `code/replay/responses.json` (2,743 recorded semantic responses: 2,450 for the 518 requests and 293 more for scoring the public samples) and makes **0 new model calls, 0 network connections and 0 tokens**. The clean-copy check (`code/evaluation/verify_clean_replay.py`) runs it in a fresh directory with no `.env`, cache or `output.csv`, with credentials removed and sockets blocked, and fails on any network attempt, any difference from the recorded request sequence or any byte difference in `output.csv`, and records the number of fresh model calls (0). A keyless replay writes its own usage report under `.cache/` and leaves this file untouched.

## Price assumptions

USD per million input/output tokens, configured as estimates on 24 October 2026 (`ProviderClient` defaults, overridable in `llm_config.json`). They are estimates, not charges.

- `gemini:gemini-3.8-flash`: $0.75 / $3.75
- `mistral:ministral-14b-latest`: $0.2 / $0.2
- `groq:openai/gpt-oss-20b`: $0.075 / $0.3
- `groq:openai/gpt-oss-120b`: $0.15 / $0.6
- `cerebras:gpt-oss-120b`: $0.35 / $0.75
- `gemini:gemini-3.1-flash-lite`: $0.25 / $1.5

Sources: [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing), [Ministral 14B](https://docs.mistral.ai/models/ministral-3-14b-25-12), [Groq models](https://console.groq.com/docs/models), [Cerebras pricing](https://www.cerebras.ai/pricing).

## Accounting notes

- 16 failed attempts reported no usage. They are excluded from measured tokens and keep a conservative reservation in the budget charge; the 4 provider cooldown waits made no HTTP call and reserved nothing.
- Gross reservations are conservative pre-request byte bounds. Settled successful calls charge measured usage, so the budget charge (9.40M) exceeds measured tokens (9.14M).
- The ledger holds no prompts, image bytes, headers or credentials.

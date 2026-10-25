# Agent design and reproducibility evaluation — 25 October 2026

Baseline: `1935026`. Prediction code reads participant data only. Public expected labels and committed baseline predictions are loaded by evaluation alone. The full 518-case comparison measures change and provenance, not hidden-label accuracy.

## Sample non-regression guard

All metrics must be nondecreasing in strict and relaxed modes, including precision so extra steps are penalized. Status accuracy compares case labels; step/field accuracy uses positional slots with missing/extra slots penalized; sequence accuracy compares whole ordered arrays. Unordered F1 excludes step_no but preserves evidence_id.

## Clean-copy reproducibility gate

Baseline 1935026 reproduced the investigator cache-miss crash with exit 1. The corrected default command was tested in two new directories without .env, runtime cache, prior case diagnostics or output.csv, with credentials removed and network blocked.

- Hash seed 17: exit 0; 518 rows; byte-identical=True; exact input order=True; same semantic request sequence=True; network attempts=0; fresh model calls=0; degraded cases=0.
- Hash seed 101: exit 0; 518 rows; byte-identical=True; exact input order=True; same semantic request sequence=True; network attempts=0; fresh model calls=0; degraded cases=0.

The replay bundle (`code/replay/responses.json`) contains 2743 actual response records: 2450 are the successful semantic requests reproduced by the 518-case run and 293 more serve the public-sample scoring, so `python3 code/evaluation/main.py` also reproduces the sample scores below without keys. It contains no completed decision rows. Bundle SHA-256: `f9871415c22a23535d5a208e49c6180052d2d2bb5b544cc87928ab1a294cbfce`.

A candidate pass exposed one policy/consent conflation. Generic independent consent validation corrected it before publication; the final artifact comes from a complete 518-case pass after that fix, with no selective recovery. Candidate and preliminary costs remain in the round totals below.

## Final public sample metrics

### Strict: PASS

- status_accuracy: 100.00% → **100.00%**.
- step_accuracy: 61.54% → **61.54%**.
- field_accuracy: 71.94% → **71.94%**.
- sequence_accuracy: 31.25% → **31.25%**.
- unordered_step_f1: 90.76% → **90.76%**.
- unordered_step_precision: 98.78% → **98.78%**.
- unordered_step_recall: 83.94% → **83.94%**.
- Correct statuses: 32/32; exact sequences: 10/32; expected/predicted steps: 193/164.

### Relaxed: PASS

- status_accuracy: 100.00% → **100.00%**.
- step_accuracy: 68.72% → **68.72%**.
- field_accuracy: 77.80% → **77.80%**.
- sequence_accuracy: 40.62% → **40.62%**.
- unordered_step_f1: 93.15% → **93.15%**.
- unordered_step_precision: 98.84% → **98.84%**.
- unordered_step_recall: 88.08% → **88.08%**.
- Correct statuses: 32/32; exact sequences: 13/32; expected/predicted steps: 193/172.

## Full 518-row diff

Changed: **0**; unchanged: **518**. Every changed row below lists participant evidence, eligible observation times and the exact step delta. Future remediation/checks intentionally have empty evidence_id; their supporting current observations are listed separately.

Media guard: all 22 previously grounded observations/ownership links are preserved under the current source/OCR validators.

All 518 rows are unchanged; no changed-row evidence ledger is required.

The decision checkpoint used a 15,000,000-token invocation ceiling; final sample verification/reporting uses the authorized 15,000,000 ceiling. Every per-case, reviewer, output and tool cap is unchanged.

## Measured stage participation

Counts are per case unless explicitly named responses/dispatches/tokens. Cached model responses count as model participation, with zero fresh inference tokens. Intent/comparison are batched globally; media extraction operates on files, not per-case calls.

- routed_cases: **487**.
- llm_investigator_cases: **345**.
- alias_search_cases: **316**.
- alias_interpretation_cases: **4**.
- any_llm_investigation_cases: **347**.
- new_http_cases: **5**.
- core_model_responses: **1347**.
- alias_model_responses: **4**.
- alias_tool_dispatches: **944**.
- reviewer_cases: **508**.
- reviewer_flagged_cases: **337**.
- reviewer_abstained_cases: **81**.
- reviewer_model_responses: **1016**.
- reviewer_tool_dispatches: **508**.
- reviewer_input_tokens: **0**.
- reviewer_output_tokens: **0**.
- intent_stage_cases: **518**.
- intent_valid_response_cases: **512**.
- comparison_valid_response_cases: **514**.
- any_postplan_model_cases: **512**.
- reviewer_valid_flags: **548**.
- reviewer_rejected_flags: **310**.
- investigator_tool_dispatches: **1882**.
- max_case_investigator_dispatches: **6**.
- investigator_budget_exhausted_cases: **0**.
- reviewer_attempted_cases: **508**.
- reviewer_unavailable_cases: **0**.
- investigator_unavailable_cases: **0**.
- Investigator result diagnostics: alias_only=142, finished=264, invalid_json=81, not_needed=25, unset=6. Invalid JSON candidates are discarded; code retains the validated plan.

- Global media extraction units: 15.

## Reviewer and final-run tokens

- Reviewer in resumed full run: 0 HTTP attempts; 1016 replays; 0 input + 0 output = 0 measured tokens; 0 unknown-usage attempts; paid equivalent $0.000000.
- Investigator in resumed full run: 13 HTTP attempts; 1339 replays; 40,571 input + 2,606 output = 43,177 measured tokens; 1 unknown-usage attempts; paid equivalent $0.008635.
- All stages in resumed full run: 13 HTTP attempts; 2438 replays; 40,571 input + 2,606 output = 43,177 measured tokens; 1 unknown-usage attempts; paid equivalent $0.008635.
- This reproducibility round, including preliminary samples: 2682 HTTP attempts; 3356 replays; 8,839,082 input + 300,899 output = 9,139,981 measured tokens; 16 unknown-usage attempts; paid equivalent $2.013057.

## Measured versus reserved tokens by provider

This accounting covers all scopes of logical run reproducible-full-v2, including preliminary samples and the fresh full pass; earlier rounds are excluded.

- gemini: measured 0 input + 0 output; gross reserved 0; unsettled reservations 0; charged 0.
- mistral: measured 7,753,396 input + 254,061 output; gross reserved 34,951,906; unsettled reservations 57,030; charged 8,064,487.
- groq: measured 17,181 input + 777 output; gross reserved 263,568; unsettled reservations 182,498; charged 200,456.
- cerebras: measured 1,068,505 input + 46,061 output; gross reserved 5,057,499; unsettled reservations 18,786; charged 1,133,352.

Gross reservations are conservative pre-request bounds; settled successful calls charge actual measured usage. Unknown/failed attempts retain unsettled reservations. Cooldown waits reserve zero tokens and make zero HTTP calls.

## Degraded cases

None. Every attempted review/investigation completed without provider-unavailable fallback.

Investigator logical response footprint including replays: 5,329,306 input + 125,995 output = 5,455,301 tokens across 1351 responses.

- Reviewer logical response footprint including replays: 2,524,632 input + 138,293 output = 2,662,925 tokens across 1016 responses. Replayed tokens are not new cost.
- Reviewer conservative charge: 3,012,289/4,000,000. Global charge: 9,398,295/15,000,000. Unknown error/interrupted attempts retain reservations.
- Reviewer limits: one optional read-only dispatch by default (configuration permits at most two), 600 output tokens per response, 45,000 persistent tokens per case/mode. Actual API cost is $0 only under the existing free-tier assumption, not billing verification. Per-model and overall costs/tokens appear in usage_report.md.

## Additional participant-created cases

- **Later deletion cannot change earlier audit**: A present record before cutoff and an absent readback afterward must remain PRESENT at the earlier audit. Result: PASS.
- **Relaxed ownership does not relax state**: A future ownership link is allowed only in relaxed mode; the same future state remains ineligible. Result: PASS.
- **Permitted tombstone reference**: A stable subject reference with four null direct identifiers is REDACTED; adding an email makes it PRESENT. Result: PASS.
- **Nondeletion with deletion-related words**: Explicit 'do not delete' while requesting information must not authorize deletion. Result: PASS.
- **Spanish deletion request**: A Spanish request to eliminate an account authorizes deletion in the temporary deterministic fallback. Result: PASS.
- **Replica survives primary deletion**: Independent physical copies must preserve both ABSENT primary and PRESENT replica observations. Result: PASS.
- **Bracketed log parsing**: Service, trace and completion event must survive a non-logfmt header. Result: PASS.

Reviewer-specific synthetic tests additionally reject unread/future citations, fabricated resources, status/step injection and unsupported flags, enforce persistent caps with replay, and exercise bounded tool handoff.

## Failures found, improvements and limits

Early review responses confused an already-absent record with a pending delete and treated future checks as current claims. The structured reviewer rules explain compliant states and future plans; no unsupported flag can create a step. Source references are bound to each inspected item rather than pooled across search hits. Provider outages preserve the code decision and appear in degraded_cases.json; nested investigation failures remain in the history. Mistral investigator fallback uses separate required-tool and schema-final turns after an exact replay exposed API error 3051. An intent correction survives the one new review handoff when authorization first resolves inside investigation. The investigator receives the same brief with the flags; review-only work uses up to three tool dispatches, with the total including alias retrieval still capped at six. Review-only flags cannot authorize an intent change. Typed resource-ID constraints and literal local subject extraction preserve media facts; source/OCR pairing remains mandatory. Provider schemas and local validators reject output-field injection; provider/tool schema restrictions use separate final turns. Expanded tool contracts made byte-based Groq admission unnecessarily restrictive; estimated TPM admission is separate from full-byte hard-budget reservations.

Sample non-regression does not establish hidden-label accuracy. Missing attribution and unavailable snapshots remain explicit gaps. COMPLETE with [] remains the previously documented empty-evidence approximation. Relaxed ownership does not relax observation/citation cutoffs. Abstention is diagnostic, never a proof of completeness. No organizer-only data, labels or case-family shortcuts are used.

## Reproduce

`python3 code/main.py --live --run-id reproducible-full-v2 --token-cap 15000000` generates root output.csv. Repeat with --cache-only for replay. Run the public evaluator with the same run ID/cap and both attribution modes; the design-report CLI accepts its saved metrics JSON. Cache content and credentials are not committed.

## Final submission hardening

Five independent fixes, each with a regression test in `code/tests/test_submission_fixes.py`:

- Remediation enforces downstream-before-source dependencies, with canonical ties, while keeping flow shutdowns and restore blocks first. Dependency evidence must meet the audit cutoff; serialization validates the resulting order.
- Malformed HTTP 200 completion envelopes (including null/array bodies and absent choices/messages) advance provider fallback without entering response caches; exhaustion becomes a stage-unavailable result.
- Strict identity resolution ignores future identity-change events, including their old values. Relaxed identity resolution is unchanged.
- Missing manifest-listed evidence produces a warning and an extraction error, preserving the rest of the batch, including when a PDF/PNG is missing in live mode.
- Intent, comparison and media outages enter degraded-case recovery alongside reviewer/investigator failures. Media outages conservatively select applicable cases because an unread file may hide its subject link. Successful retries clear the failure markers.

The repository suite passes all 138 tests. The source archive omits AGENTS.md, so its repository-only integrity check is skipped: 138 tests run, 137 pass, one skips. A fresh keyless, network-blocked `python3 code/evaluation/main.py` reproduces all strict and relaxed metrics above, with no unavailable stages; all seven custom cases pass. The strict fix does not change aliases on the supplied requests, so the sample numbers and shipped model-response bundle remain unchanged.

After all five fixes, `python3 code/evaluation/verify_clean_replay.py` passes seeds 17 and 101 with only python3 on PATH. Both runs reproduce all 518 rows byte-for-byte and the same 2,450-response semantic sequence, with zero network attempts, zero fresh model calls and zero degraded cases. Output SHA-256 remains `ca3ee1828ffc8d28392d22fc04a23a7d61f32094891870d434ba9ff05d1da5e9`.

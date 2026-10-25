# Agent design evaluation — 25 October 2026

Baseline: `838bd2e`. Prediction code reads participant data only. Public expected labels and committed baseline predictions are loaded by evaluation alone. The full 518-case comparison measures change and provenance, not hidden-label accuracy.

## Sample non-regression guard

All metrics must be nondecreasing in strict and relaxed modes, including precision so extra steps are penalized. Status accuracy compares case labels; step/field accuracy uses positional slots with missing/extra slots penalized; sequence accuracy compares whole ordered arrays. Unordered F1 excludes step_no but preserves evidence_id.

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

Media guard: all 21 previously grounded observations/ownership links are preserved under the current source/OCR validators.

Targeted recovery: 104 case executions over 1 pass(es); final degraded cases: 0. Cooldown waits: 5 events, 173.504 seconds, zero HTTP attempts and zero token reservations.

All 518 rows are unchanged; no changed-row evidence ledger is required.

The decision checkpoint used a 10,000,000-token invocation ceiling; final sample verification/reporting uses the authorized 15,000,000 ceiling. Every per-case, reviewer, output and tool cap is unchanged.

## Measured stage participation

Counts are per case unless explicitly named responses/dispatches/tokens. Cached model responses count as model participation, with zero fresh inference tokens. Intent/comparison are batched globally; media extraction operates on files, not per-case calls.

- routed_cases: **447**.
- llm_investigator_cases: **271**.
- alias_search_cases: **316**.
- alias_interpretation_cases: **2**.
- any_llm_investigation_cases: **273**.
- new_http_cases: **360**.
- core_model_responses: **1033**.
- alias_model_responses: **2**.
- alias_tool_dispatches: **948**.
- reviewer_cases: **508**.
- reviewer_flagged_cases: **263**.
- reviewer_abstained_cases: **133**.
- reviewer_model_responses: **1016**.
- reviewer_tool_dispatches: **490**.
- reviewer_input_tokens: **1703839**.
- reviewer_output_tokens: **79932**.
- intent_stage_cases: **518**.
- intent_valid_response_cases: **512**.
- comparison_valid_response_cases: **514**.
- any_postplan_model_cases: **512**.
- reviewer_valid_flags: **435**.
- reviewer_rejected_flags: **260**.
- investigator_tool_dispatches: **1631**.
- max_case_investigator_dispatches: **6**.
- investigator_budget_exhausted_cases: **0**.
- reviewer_attempted_cases: **508**.
- reviewer_unavailable_cases: **0**.
- investigator_unavailable_cases: **0**.
- Investigator result diagnostics: alias_only=176, finished=195, invalid_json=76, not_needed=65, unset=6. Invalid JSON candidates are discarded; code retains the validated plan.

- Global media extraction units: 15.

## Reviewer and final-run tokens

- Reviewer in resumed full run: 1023 HTTP attempts; 461 replays; 2,515,151 input + 118,591 output = 2,633,742 measured tokens; 7 unknown-usage attempts; paid equivalent $0.544469.
- Investigator in resumed full run: 1065 HTTP attempts; 400 replays; 4,085,238 input + 115,115 output = 4,200,353 measured tokens; 20 unknown-usage attempts; paid equivalent $1.026578.
- All stages in resumed full run: 2088 HTTP attempts; 1442 replays; 6,600,389 input + 233,706 output = 6,834,095 measured tokens; 27 unknown-usage attempts; paid equivalent $1.571048.
- Whole design round, including interrupted/development samples: 3046 HTTP attempts; 3848 replays; 8,765,032 input + 384,326 output = 9,149,358 measured tokens; 94 unknown-usage attempts; paid equivalent $2.233145.

## Measured versus reserved tokens by provider

This accounting covers every scope and resume of logical run reviewer-contract-v1. Older exploratory run IDs appear separately in the whole design-round totals.

- gemini: measured 0 input + 0 output; gross reserved 0; unsettled reservations 0; charged 0.
- mistral: measured 5,607,458 input + 190,605 output; gross reserved 25,328,446; unsettled reservations 211,435; charged 6,009,498.
- groq: measured 162,698 input + 8,830 output; gross reserved 1,190,472; unsettled reservations 446,230; charged 617,758.
- cerebras: measured 1,528,009 input + 68,368 output; gross reserved 7,248,922; unsettled reservations 125,482; charged 1,721,859.

Gross reservations are conservative pre-request bounds; settled successful calls charge actual measured usage. Unknown/failed attempts retain unsettled reservations. Cooldown waits reserve zero tokens and make zero HTTP calls.

## Degraded cases

None. Every attempted review/investigation completed without provider-unavailable fallback.

Investigator logical response footprint including replays: 5,624,456 input + 164,239 output = 5,788,695 tokens across 1445 responses.

- Reviewer logical response footprint including replays: 3,653,841 input + 174,611 output = 3,828,452 tokens across 1477 responses. Replayed tokens are not new cost.
- Reviewer conservative charge: 2,976,009/4,000,000. Global charge: 8,349,115/15,000,000. Unknown error/interrupted attempts retain reservations.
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

`python3 code/main.py --live --run-id reviewer-contract-v1 --token-cap 15000000` generates root output.csv. Repeat with --cache-only for replay. Run the public evaluator with the same run ID/cap and both attribution modes; the design-report CLI accepts its saved metrics JSON. Cache content and credentials are not committed.

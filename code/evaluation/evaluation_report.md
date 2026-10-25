# Evaluation after the account ownership tie-breaker

Baseline commit: `a8807fb6f3806a79efae42e912638aba87b5b6d5`. Accuracy uses only the 32 public samples; the 518 evaluation cases have no public labels.

## Public samples

The deterministic relaxed ablation adds exactly six account VERIFY_RECORD_ABSENT steps: case_18, case_20, case_22, case_25, case_31 and case_32. All six occur in sample_output.csv; none are removed and no status changes. Strict deterministic attribution separately gains four valid checks. The final model-assisted sample metrics are:

### strict

- status_accuracy: 100.00%.
- step_accuracy: 66.67%.
- field_accuracy: 75.46%.
- sequence_accuracy: 34.38%.
- unordered_step_precision: 98.81%.
- unordered_step_recall: 86.01%.
- unordered_step_f1: 91.97%.

Expected steps: 193; predicted steps: 168; exact sequences: 11/32.

### relaxed

- status_accuracy: 100.00%.
- step_accuracy: 76.92%.
- field_accuracy: 83.37%.
- sequence_accuracy: 50.00%.
- unordered_step_precision: 98.88%.
- unordered_step_recall: 91.19%.
- unordered_step_f1: 94.88%.

Expected steps: 193; predicted steps: 178; exact sequences: 16/32.

Status compares labels; step and field scores compare positional slots, penalizing missing/extra slots. Sequence compares whole ordered arrays. Unordered scores ignore step_no and preserve evidence_id. All seven metrics meet or exceed the preceding refresh in both modes.

## Full-output change guard

Exactly 68 of 518 rows gain one account_service / VERIFICATION / VERIFY_RECORD_ABSENT / ABSENT step; 450 rows are unchanged. Statuses, existing semantic steps and their relative order are preserved. Numbering remains consecutive. The same 68-step delta occurs in the deterministic ablation. The guarded live candidate is compared with the saved baseline before publication; any other semantic addition, removal, reordering or status change stops publication.

Changed cases: case_54, case_97, case_111, case_123, case_124, case_128, case_130, case_131, case_132, case_149, case_150, case_151, case_158, case_159, case_160, case_174, case_178, case_179, case_180, case_181, case_183, case_184, case_197, case_204, case_209, case_210, case_248, case_250, case_254, case_256, case_276, case_288, case_291, case_296, case_305, case_306, case_309, case_310, case_312, case_329, case_330, case_344, case_350, case_351, case_352, case_358, case_360, case_431, case_432, case_445, case_446, case_449, case_450, case_451, case_456, case_458, case_459, case_460, case_473, case_474, case_476, case_479, case_496, case_498, case_524, case_530, case_532, case_545.

Reported outcomes narrow ownership candidates only after the existing primary-slot filter, only for account_service and only when one compatible subject remains. State and citation eligibility still come from independently reconstructed participant evidence. No reported outcome proves absence. The earlier eight legal-service/log changes remain part of the baseline and are documented in [data_fix_report.md](data_fix_report.md).

## Invalid results and unavailable stages

Unavailable cases: 0. Invalid investigator result cases: 82; invalid attempts: 82; invalid alias interpretation cases: 1. Invalid results are discarded and remain distinct from provider/cache unavailability.

- alias_only: 112.
- finished: 280.
- invalid_json: 82.
- not_needed: 38.
- unset: 6.

## Stage participation

- routed_cases: 474.
- llm_investigator_cases: 362.
- alias_search_cases: 262.
- alias_interpretation_cases: 8.
- any_llm_investigation_cases: 366.
- new_http_cases: 71.
- core_model_responses: 1410.
- alias_model_responses: 8.
- alias_tool_dispatches: 782.
- reviewer_cases: 508.
- reviewer_flagged_cases: 354.
- reviewer_abstained_cases: 73.
- reviewer_model_responses: 1016.
- reviewer_tool_dispatches: 508.
- reviewer_input_tokens: 359226.
- reviewer_output_tokens: 22529.
- intent_stage_cases: 518.
- intent_valid_response_cases: 512.
- comparison_valid_response_cases: 514.
- any_postplan_model_cases: 512.
- reviewer_valid_flags: 571.
- reviewer_rejected_flags: 315.
- investigator_tool_dispatches: 1763.
- max_case_investigator_dispatches: 6.
- investigator_budget_exhausted_cases: 0.
- reviewer_attempted_cases: 508.
- reviewer_unavailable_cases: 0.
- investigator_unavailable_cases: 0.
- investigator_invalid_result_cases: 82.
- investigator_invalid_result_attempts: 82.
- investigator_alias_invalid_response_cases: 1.

Global media units: 15; extraction errors: 0.

## Run and replay

Run `account-outcome-20261025`: 386 fresh HTTP attempts; 1,388,547 measured tokens; estimated paid equivalent $0.316628. All caps and role configuration are unchanged. Per-model and cumulative accounting is in usage_report.md.
Output SHA-256: `68eb91baab3ef10ebb1edb6f2ee52f082d6336865431eafb65a67aaf576849ab`.
Replay: 2,816 records (2,517 full and 299 additional sample); bundle SHA-256 `d2fa47ec6894e9335f1f7716f0be90554ebf060a82e8039dc2d678e27f1989e5`.

## Participant-created regressions

- Later deletion cannot change an earlier audit; relaxed ownership never relaxes state/citation cutoffs.
- Tombstones preserve the permitted stable reference after direct-identifier redaction.
- Explicit non-deletion and Spanish deletion requests exercise intent separately.
- A surviving replica remains present after primary deletion; bracketed logs preserve trace metadata.
- Held legal records retain cutoff-aware presence checks; escaped redaction quotes stay intact.
- Invalid investigator results are counted separately from outages.
- Account outcome mapping covers COMPLETE/SUCCESS, NOT_STARTED/FAILED and PARTIALLY_COMPLETE/PARTIAL or SUCCESS; singleton ownership exposes no state.
- Zero/multiple compatible candidates keep the original tie; non-account events are unchanged; established primary slots take precedence.

Seven standalone custom cases and all 143 unit tests pass. The archive omits AGENTS.md and skips the corresponding repository-integrity test.

## Limits and reproduction

Missing ownership/state evidence remains a coverage gap. COMPLETE with an empty array follows the earlier organizer clarification. Relaxed attribution may use later ownership evidence, while every state assertion and citation must remain eligible at audit_at. Sample scores do not establish hidden-label accuracy; no organizer-only data or case-family shortcuts enter predictions.

`python3 code/main.py` reproduces the full output keyless. `python3 code/evaluation/main.py` scores both sample modes. `python3 code/evaluation/verify_clean_replay.py` checks two fresh Python-only, network-blocked copies. `python3 -m unittest discover -s code/tests -v` runs the 143 tests.

## Fresh keyless verification

The updated bundle passes `verify_clean_replay.py` for hash seeds 17 and 101 with only python3 on PATH: exit 0, 518 byte-identical rows, the same 2,517-response semantic sequence, zero network attempts, zero fresh model calls and zero unavailable cases. A separate fresh Python-only keyless evaluator reproduces both sample modes exactly and passes all seven custom cases.

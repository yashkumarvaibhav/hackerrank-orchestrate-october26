# Evaluation after legal-service and escaped-log fixes

Baseline: `8d9e2d6`. All correctness metrics use only the 32 public samples. The full 518 requests have no public labels; their diff establishes provenance and scope, not hidden-label accuracy.

## Public samples: non-regression

Status compares case labels. Step and field accuracy use positional slots and penalize missing/extra slots. Sequence compares whole ordered arrays. Unordered precision/recall/F1 ignore step_no but preserve evidence_id. All seven metrics below are at least their baseline values in both modes.

### relaxed: PASS

- field_accuracy: 77.80%.
- sequence_accuracy: 40.62%.
- status_accuracy: 100.00%.
- step_accuracy: 68.72%.
- unordered_step_f1: 93.15%.
- unordered_step_precision: 98.84%.
- unordered_step_recall: 88.08%.

### strict: PASS

- field_accuracy: 71.94%.
- sequence_accuracy: 31.25%.
- status_accuracy: 100.00%.
- step_accuracy: 61.54%.
- unordered_step_f1: 90.76%.
- unordered_step_precision: 98.78%.
- unordered_step_recall: 83.94%.

## Every full-output change

8 changed rows, 510 unchanged rows; no status changes. Changed cases: case_220, case_261, case_264, case_432, case_460, case_473, case_505, case_511.
Each row gains one policy-required verification. Two additional INCOMPLETE rows (case_220 and case_432) have pre-existing relaxed ownership links but no eligible current observation; the legal category fix activates existing blank-citation future-retention checks for them. The initial guard pause was resolved by this direct code/evidence explanation, without replacing or filtering model responses. The exact added/removed steps, renumbering and participant evidence with capture/observation cutoffs are in [data_fix_report.md](data_fix_report.md); full before/after arrays are in [data_fix_changes.json](data_fix_changes.json). A guard rejects status changes, changes outside cases with reconstructed source deltas or newly categorized pre-existing future-retention obligations, and step changes on other resources before output publication.

## Invalid results versus unavailable stages

Unavailable cases: 0. This means no attempted provider/cache stage remained unavailable; it does not mean all model results were valid.
Invalid investigator result cases: 80; invalid attempts across investigation histories: 80. This counts invalid_* results and round-limit results, separately from provider unavailability.
Cases with an invalid alias interpretation response: 1.

Investigator status counts across histories:

- alias_only: 141.
- finished: 266.
- invalid_json: 80.
- not_needed: 25.
- unset: 6.

Invalid outputs are discarded under the existing validators; these counters do not change routing, status, steps or degraded-case selection. Successful/invalid/abstained outcomes must not be conflated with network/cache outages.

## Stage participation

- routed_cases: 487.
- llm_investigator_cases: 346.
- alias_search_cases: 316.
- alias_interpretation_cases: 6.
- any_llm_investigation_cases: 348.
- new_http_cases: 0.
- core_model_responses: 1345.
- alias_model_responses: 6.
- alias_tool_dispatches: 944.
- reviewer_cases: 508.
- reviewer_flagged_cases: 337.
- reviewer_abstained_cases: 81.
- reviewer_model_responses: 1016.
- reviewer_tool_dispatches: 508.
- reviewer_input_tokens: 0.
- reviewer_output_tokens: 0.
- intent_stage_cases: 518.
- intent_valid_response_cases: 512.
- comparison_valid_response_cases: 514.
- any_postplan_model_cases: 512.
- reviewer_valid_flags: 552.
- reviewer_rejected_flags: 311.
- investigator_tool_dispatches: 1880.
- max_case_investigator_dispatches: 6.
- investigator_budget_exhausted_cases: 0.
- reviewer_attempted_cases: 508.
- reviewer_unavailable_cases: 0.
- investigator_unavailable_cases: 0.
- investigator_invalid_result_cases: 80.
- investigator_invalid_result_attempts: 80.
- investigator_alias_invalid_response_cases: 1.

Global media units: 15; extraction errors: 0.

## Live refresh and reproducibility

Logical run: `data-fixes-20261025`; 62 fresh HTTP attempts, 246,002 measured tokens, estimated paid equivalent $0.055841. Provider/model and cumulative baseline accounting are in usage_report.md.
Full output SHA-256: `39b68d4aff1dfb9dfbf1999c16d28558f02b1e2fbb3b723f4a8be5fa1952af71`.
Replay: 2,743 response/control records; full-scope requests 2,450, additional sample-only requests 293; bundle SHA-256 `679a90f48646fdfb0ee8c8ff827b6b87c0043df2800777b6e2c458cce8886867`.
The source archive is built from README.md and code/ only, excluding caches, bytecode, environment files and nested archives. The test suite has 141 tests; the archive skips its repository-only integrity check because AGENTS.md is intentionally absent.

## Additional participant-created cases and regressions

- Later deletion cannot change an earlier audit.
- Relaxed ownership never relaxes state/citation cutoffs.
- Permitted tombstone stable references survive direct-identifier redaction.
- Explicit non-deletion language does not authorize deletion.
- Spanish deletion language authorizes deletion.
- A surviving replica remains present after primary deletion.
- Bracketed service logs preserve trace/event information.
- Real legal_hold_4743: category, hold deadline, cited COMPLETE presence verification, blank-citation INCOMPLETE verification, hold expiry and explicit release.
- Real evidence_25 line 24: exact wrapper quote removal preserves the redacted message and timestamp.
- Invalid investigator results remain separate from unavailable stages, without mutating decisions.

## Remaining limits

Sample metrics do not establish hidden-label accuracy. Missing attribution and unavailable snapshots remain coverage gaps. COMPLETE with an empty array follows the previously documented organizer clarification. Relaxed attribution permits later ownership evidence but still bounds state/citations by audit_at. Rejected model candidates and abstentions are not proofs of completeness. No organizer-only files or case-family shortcuts enter predictions.

## Reproduce

`python3 code/main.py` replays the full dataset without keys. `python3 code/evaluation/main.py` reproduces both public-sample modes. `python3 code/evaluation/verify_clean_replay.py` validates two clean Python-only hash seeds. `python3 -m unittest discover -s code/tests -v` runs all 141 tests.

## Fresh keyless verification

The updated bundle passes `code/evaluation/verify_clean_replay.py` for hash seeds 17 and 101 with only python3 on PATH: exit 0, 518 byte-identical rows, the same 2,450-response semantic sequence, zero network attempts, zero fresh model calls and zero unavailable cases. A separate fresh keyless `python3 code/evaluation/main.py` run reproduces both sample modes exactly, and all seven custom cases pass. Invalid model-result counters remain separate from unavailability.

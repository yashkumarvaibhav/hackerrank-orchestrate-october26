# Public-sample evaluation

## Run and metric definitions

Command: `python3 code/evaluation/main.py`. The engine uses only participant evidence and rules; public expected labels are read by the scorer alone. Live providers supply validated facts and semantic intent. Numeric case ordering is used.

- Status accuracy: correct deletion status / 32 cases.
- Step accuracy: exact seven-field equality at each array position; denominator is the sum of max(expected length, predicted length) per case.
- Field accuracy: equal fields at the same array position, divided by seven times that same step-slot denominator. Missing/extra steps are penalized.
- Sequence accuracy: entire ordered step array exactly equals expected; combined exact also requires correct status.
- Unordered step F1: multiset exact matching excluding step_no, retaining evidence_id; provided to distinguish discovery errors from positional shifts.

## Strict attribution

- Status: **100.00%** (32/32).
- Step accuracy: **61.54%** (120/195 slots).
- Field accuracy: **71.94%**.
- Sequence: **31.25%** (10/32).
- Combined exact case: 31.25%.
- Unordered step F1: 90.76%; precision 98.78%; recall 83.94%.
- Expected steps: 193; predicted steps: 164; uncertain cases: 21.

Per-field positional accuracy: step_no 83.08%; phase 83.08%; system_id 61.54%; resource_id 61.54%; operation 65.64%; state 65.64%; evidence_id 83.08%.

Failure groups overlap; counts below are affected cases, not additive error totals.

- missing_resources_or_attribution: **20 cases**; examples: case_02, case_03, case_04, case_08, case_09, case_10, case_18, case_20.
- artifact_semantics_pending: **5 cases**; examples: case_08, case_17, case_21, case_24, case_29.
- extra_resources_or_policy_scope: **2 cases**; examples: case_11, case_17.
- state_evidence_unavailable_at_cutoff: **1 cases**; examples: case_17.

Status confusion: COMPLETE -> COMPLETE: 10; INCOMPLETE -> INCOMPLETE: 22.

## Relaxed attribution

- Status: **100.00%** (32/32).
- Step accuracy: **68.72%** (134/195 slots).
- Field accuracy: **77.80%**.
- Sequence: **40.62%** (13/32).
- Combined exact case: 40.62%.
- Unordered step F1: 93.15%; precision 98.84%; recall 88.08%.
- Expected steps: 193; predicted steps: 172; uncertain cases: 23.

Per-field positional accuracy: step_no 87.18%; phase 87.18%; system_id 68.72%; resource_id 68.72%; operation 72.82%; state 72.82%; evidence_id 87.18%.

Failure groups overlap; counts below are affected cases, not additive error totals.

- missing_resources_or_attribution: **17 cases**; examples: case_02, case_03, case_04, case_08, case_10, case_18, case_20, case_21.
- artifact_semantics_pending: **4 cases**; examples: case_08, case_17, case_21, case_29.
- state_evidence_unavailable_at_cutoff: **3 cases**; examples: case_17, case_23, case_29.
- extra_resources_or_policy_scope: **2 cases**; examples: case_11, case_17.

Status confusion: COMPLETE -> COMPLETE: 10; INCOMPLETE -> INCOMPLETE: 22.

## Additional participant-created evaluation cases

These fixtures are independent synthetic unit scenarios. Their IDs and expectations occur only in tests/evaluation, never in prediction logic.

- **Later deletion cannot change earlier audit**: A present record before cutoff and an absent readback afterward must remain PRESENT at the earlier audit. Result: PASS.
- **Relaxed ownership does not relax state**: A future ownership link is allowed only in relaxed mode; the same future state remains ineligible. Result: PASS.
- **Permitted tombstone reference**: A stable subject reference with four null direct identifiers is REDACTED; adding an email makes it PRESENT. Result: PASS.
- **Nondeletion with deletion-related words**: Explicit 'do not delete' while requesting information must not authorize deletion. Result: PASS.
- **Spanish deletion request**: A Spanish request to eliminate an account authorizes deletion in the temporary deterministic fallback. Result: PASS.
- **Replica survives primary deletion**: Independent physical copies must preserve both ABSENT primary and PRESENT replica observations. Result: PASS.
- **Bracketed log parsing**: Service, trace and completion event must survive a non-logfmt header. Result: PASS.

## Historical deterministic baseline and current live pipeline

- strict status_accuracy: 90.62% → 100.00% (+9.38 percentage points).
- strict step_accuracy: 59.49% → 61.54% (+2.05 percentage points).
- strict field_accuracy: 69.96% → 71.94% (+1.98 percentage points).
- strict sequence_accuracy: 28.12% → 31.25% (+3.12 percentage points).
- strict unordered_step_f1: 89.27% → 90.76% (+1.49 percentage points).
- relaxed status_accuracy: 90.62% → 100.00% (+9.38 percentage points).
- relaxed step_accuracy: 66.67% → 68.72% (+2.05 percentage points).
- relaxed field_accuracy: 75.82% → 77.80% (+1.98 percentage points).
- relaxed sequence_accuracy: 37.50% → 40.62% (+3.12 percentage points).
- relaxed unordered_step_f1: 91.71% → 93.15% (+1.44 percentage points).

## Failures found and improvements made

PNG vision reads each image once per model/prompt/content cache key; PDFs use one request over clean pdftotext output for the complete document. Candidate facts are checked against the participant identifier/resource catalogs or bounded OCR matches for PNGs, verbatim text for PDFs, source citations and cutoff times. Unresolved OCR-grounded people are never relabeled as known subjects. The read-only investigator uses the OpenAI tool-call protocol with at most six calls, then code validates candidates and replans affected cases.

Intent runs on every unique request text with Ministral and a separate Groq comparison. Missing, ambiguous or conflicting outputs and regex disagreements enter investigation. Final status, policy, operation order and serialization remain code-owned. No hidden labels or sample expected steps enter prediction prompts.

Media validation covered 15 media-file units. Code accepted 28 of 50 candidates. Rejected candidates remain unused; source IDs and per-file diagnostics are retained in full_run.json. Rejection counts: no_identifiers: 8; resource_not_grounded: 1; resource_not_in_span: 13.

Intent comparison over unique texts: {"comparison_regex_disagreements": 7, "comparison_valid": 398, "flagged_texts": 13, "model_disagreements": 5, "primary_regex_disagreements": 0, "primary_valid": 390, "unique_texts": 398}. Unresolved attribution, unavailable pre-cutoff state and rejected unsupported spans remain diagnostics; no resource IDs are guessed.

A first live evaluation exposed an intent-review scope error: deletion-audit confirmation and shared-context redaction requests were incorrectly classified as non-applicable. The intent_review prompt now explains that prior deletion audits and scoped identity removal are applicable; generic access, correction, export and marketing-only requests remain non-deletion. The intermediate measured regression is preserved in intent_scope_regression.json.

Sample metrics do not estimate hidden-label full-dataset accuracy. See usage_report.md for measured calls, token accounting, free-tier cost assumptions and paid-equivalent estimates.

# Accuracy and reproducibility round

Baseline local commit: `d89eee4b625f82b1210976a685b49a5ae1087492`. The baseline predictions are read only by this evaluator; audit code cannot load them.

## Per-file media acceptance

Counts are accepted/candidate facts. PNGs now use vision with participant-catalog or bounded OCR grounding. PDFs use one clean text request for the complete document. Context facts are retained separately and never invent deletion resource IDs or output steps.

- **evidence_04 — account_admin_console_20260926.png**: 1/10 → **1/2**. observation: 1. Models: gemini-3.1-flash-lite.
- **evidence_09 — search_index_inspector_20260901.png**: 0/1 → **1/2**. observation: 1. Models: gemini-3.1-flash-lite.
- **evidence_14 — connector_management_console_20260807.png**: 0/2 → **2/2**. observation: 2. Models: gemini-3.1-flash-lite.
- **evidence_18 — account_history_report_20260718.pdf**: 0/0 → **1/3**. context: 1. Models: gemini-3.1-flash-lite.
- **evidence_19 — analytics_profile_view_20260713.png**: 1/4 → **1/1**. observation: 1. Models: gemini-3.1-flash-lite.
- **evidence_23 — customer_export_console_20260618.png**: 0/2 → **3/4**. observation: 3. Models: gemini-3.1-flash-lite.
- **evidence_27 — legal_retention_register_20260529.pdf**: 0/0 → **6/7**. context: 6. Models: gemini-3.1-flash-lite.
- **evidence_28 — support_ticket_console_20260524.png**: 0/1 → **1/1**. observation: 1. Models: gemini-3.1-flash-lite.
- **evidence_32 — backup_restore_console_20260429.png**: 0/5 → **3/4**. ownership: 3. Models: gemini-3.1-flash-lite.
- **evidence_37 — security_audit_explorer_20260905.png**: 0/6 → **6/6**. observation: 6. Models: gemini-3.1-flash-lite.
- **evidence_42 — deleted_account_reference_20260310.png**: 0/0 → **0/4**. . Models: gemini-3.1-flash-lite.
- **evidence_46 — object_storage_browser_20260213.png**: 0/0 → **0/8**. . Models: gemini-3.1-flash-lite.
- **evidence_55 — security_retention_extract.pdf**: 1/1 → **1/2**. observation: 1. Models: gemini-3.1-flash-lite.
- **evidence_58 — delivery_correction_attachment.pdf**: 1/1 → **1/3**. observation: 1. Models: gemini-3.1-flash-lite.
- **evidence_60 — marketing_profile_console.png**: 0/4 → **1/1**. observation: 1. Models: gemini-3.1-flash-lite.

## Sample metrics against this baseline

- strict status_accuracy: 93.75% → **100.00%**.
- strict step_accuracy: 61.54% → **61.54%**.
- strict field_accuracy: 71.94% → **71.94%**.
- strict sequence_accuracy: 31.25% → **31.25%**.
- strict unordered_step_f1: 90.76% → **90.76%**.
- relaxed status_accuracy: 93.75% → **100.00%**.
- relaxed step_accuracy: 68.72% → **68.72%**.
- relaxed field_accuracy: 77.80% → **77.80%**.
- relaxed sequence_accuracy: 40.62% → **40.62%**.
- relaxed unordered_step_f1: 93.15% → **93.15%**.

## Full 518-row prediction diff

- Changed rows: **32**; unchanged rows: **486**; status changes: **6**.
- Before mix: {"COMPLETE": 159, "INCOMPLETE": 349, "NOT_APPLICABLE": 10}.
- After mix: {"COMPLETE": 157, "INCOMPLETE": 351, "NOT_APPLICABLE": 10}.

- case_35: COMPLETE → INCOMPLETE; steps 2 → 5; added 5, removed 2.
- case_39: COMPLETE → INCOMPLETE; steps 2 → 6; added 6, removed 2.
- case_45: COMPLETE → COMPLETE; steps 1 → 6; added 6, removed 1.
- case_52: COMPLETE → INCOMPLETE; steps 3 → 6; added 6, removed 3.
- case_53: COMPLETE → INCOMPLETE; steps 1 → 5; added 5, removed 1.
- case_61: INCOMPLETE → COMPLETE; steps 0 → 0; added 0, removed 0.
- case_63: INCOMPLETE → COMPLETE; steps 0 → 0; added 0, removed 0.
- case_234: INCOMPLETE → INCOMPLETE; steps 7 → 8; added 1, removed 0.
- case_236: INCOMPLETE → INCOMPLETE; steps 7 → 8; added 1, removed 0.
- case_237: INCOMPLETE → INCOMPLETE; steps 6 → 7; added 1, removed 0.
- case_240: INCOMPLETE → INCOMPLETE; steps 6 → 8; added 2, removed 0.
- case_241: INCOMPLETE → INCOMPLETE; steps 6 → 8; added 2, removed 0.
- case_242: INCOMPLETE → INCOMPLETE; steps 6 → 8; added 2, removed 0.
- case_333: INCOMPLETE → INCOMPLETE; steps 6 → 7; added 1, removed 0.
- case_334: INCOMPLETE → INCOMPLETE; steps 6 → 8; added 2, removed 0.
- case_335: COMPLETE → COMPLETE; steps 4 → 5; added 1, removed 0.
- case_336: COMPLETE → COMPLETE; steps 1 → 2; added 1, removed 0.
- case_337: INCOMPLETE → INCOMPLETE; steps 6 → 8; added 2, removed 0.
- case_338: INCOMPLETE → INCOMPLETE; steps 6 → 8; added 2, removed 0.
- case_339: COMPLETE → COMPLETE; steps 1 → 2; added 1, removed 0.
- case_340: INCOMPLETE → INCOMPLETE; steps 6 → 8; added 2, removed 0.
- case_341: INCOMPLETE → INCOMPLETE; steps 7 → 8; added 1, removed 0.
- case_342: INCOMPLETE → INCOMPLETE; steps 3 → 5; added 2, removed 0.
- case_483: INCOMPLETE → INCOMPLETE; steps 12 → 14; added 2, removed 0.
- case_484: INCOMPLETE → INCOMPLETE; steps 3 → 5; added 2, removed 0.
- case_485: INCOMPLETE → INCOMPLETE; steps 7 → 8; added 1, removed 0.
- case_487: INCOMPLETE → INCOMPLETE; steps 12 → 13; added 1, removed 0.
- case_488: INCOMPLETE → INCOMPLETE; steps 6 → 8; added 2, removed 0.
- case_489: INCOMPLETE → INCOMPLETE; steps 6 → 8; added 2, removed 0.
- case_490: INCOMPLETE → INCOMPLETE; steps 6 → 8; added 2, removed 0.
- case_491: COMPLETE → COMPLETE; steps 2 → 3; added 1, removed 0.
- case_492: INCOMPLETE → INCOMPLETE; steps 12 → 14; added 2, removed 0.

Status-change evidence:

- Evidence for case_35: evidence_09 — search_service/search_428 — REPORT_REMAINING_RECORD.
- Evidence for case_39: evidence_14 — integration_service/data_flow_1121 — REPORT_ACTIVE_DATA_FLOW.
- Evidence for case_52: evidence_23 — export_service/export_1260 — REPORT_REMAINING_RECORD.
- Evidence for case_53: evidence_28 — support_platform/support_1034 — REPORT_EXPOSED_PII.

## COMPLETE coverage limitation and ownership search

The committed snapshot reproduces **81/159 COMPLETE** rows with the specified account_resource_unattributed or state_unavailable flags. The current run has **70/157 COMPLETE** rows with those flags: 67 lack an attributed account and 5 lack an eligible state for at least one known resource (overlap 2).

The additional search inspects exact subject/resource references in local JSON objects and identity/resource pairs joined within a log trace, including failed operations and starts. Operational-history rows now use their own logical system, record type and event time, rather than the parent storage service and snapshot time; a later manifest capture still prevents earlier state use. Such events establish ownership only, never deletion state. Whole-file proximity, neighboring customers, shared report windows without an independent anchor, and resource-ID suffixes are not used to resolve ownership. Clean PDF order/retention references were also searched across the remaining participant text/SQL/JSON/log evidence; those references have no matching resource records.

New account attributions among the originally flagged COMPLETE rows: **3**. A missing mapping or unavailable pre-cutoff snapshot alone does not change COMPLETE to INCOMPLETE. Any COMPLETE-to-INCOMPLETE change listed above has a cited new policy violation; it is not a missing-proof downgrade. The remaining rows reflect absence of observed violations; some have eligible verification and some have no available checks under the explicit empty-evidence convention. They are not a complete proof that every unlocated copy is absent. This limitation is explicit; no hidden-label accuracy is claimed.

- Recovered case_335: {"account_service/account_8892": ["activity_1406", "evidence_31"]}.
- Recovered case_336: {"account_service/account_2282": ["activity_1405", "evidence_31"]}.
- Recovered case_339: {"account_service/account_1340": ["activity_1348", "evidence_31"]}.

Remaining COMPLETE coverage gaps:

- case_33: state_unavailable:export_service/export_1842; state_unavailable:security_service/audit_record_8486.
- case_45: account_resource_unattributed.
- case_46: state_unavailable:backup_service/backup_3245; state_unavailable:identity_service/tombstone_17; state_unavailable:security_service/audit_record_1797.
- case_55: state_unavailable:backup_service/backup_9287; state_unavailable:security_service/audit_record_2857.
- case_57: account_resource_unattributed.
- case_58: account_resource_unattributed.
- case_59: account_resource_unattributed.
- case_60: account_resource_unattributed.
- case_61: account_resource_unattributed; state_unavailable:object_storage/object_19; state_unavailable:support_platform/support_001.
- case_63: account_resource_unattributed; state_unavailable:marketing_platform/marketing_001.
- case_97: account_resource_unattributed.
- case_107: account_resource_unattributed.
- case_108: account_resource_unattributed.
- case_111: account_resource_unattributed.
- case_112: account_resource_unattributed.
- case_150: account_resource_unattributed.
- case_151: account_resource_unattributed.
- case_155: account_resource_unattributed.
- case_157: account_resource_unattributed.
- case_162: account_resource_unattributed.
- case_178: account_resource_unattributed.
- case_183: account_resource_unattributed.
- case_190: account_resource_unattributed.
- case_191: account_resource_unattributed.
- case_204: account_resource_unattributed.
- case_206: account_resource_unattributed.
- case_225: account_resource_unattributed.
- case_226: account_resource_unattributed.
- case_243: account_resource_unattributed.
- case_244: account_resource_unattributed.
- case_257: account_resource_unattributed.
- case_274: account_resource_unattributed.
- case_276: account_resource_unattributed.
- case_277: account_resource_unattributed.
- case_294: account_resource_unattributed.
- case_295: account_resource_unattributed.
- case_297: account_resource_unattributed.
- case_299: account_resource_unattributed.
- case_304: account_resource_unattributed.
- case_308: account_resource_unattributed.
- case_309: account_resource_unattributed.
- case_345: account_resource_unattributed.
- case_346: account_resource_unattributed.
- case_351: account_resource_unattributed.
- case_354: account_resource_unattributed.
- case_362: account_resource_unattributed.
- case_393: account_resource_unattributed.
- case_395: account_resource_unattributed.
- case_398: account_resource_unattributed.
- case_408: account_resource_unattributed.
- case_409: account_resource_unattributed.
- case_411: account_resource_unattributed.
- case_412: account_resource_unattributed.
- case_427: account_resource_unattributed.
- case_448: account_resource_unattributed.
- case_456: account_resource_unattributed.
- case_457: account_resource_unattributed.
- case_458: account_resource_unattributed.
- case_480: account_resource_unattributed.
- case_494: account_resource_unattributed.
- case_497: account_resource_unattributed.
- case_506: account_resource_unattributed.
- case_512: account_resource_unattributed.
- case_524: account_resource_unattributed.
- case_530: account_resource_unattributed.
- case_532: account_resource_unattributed.
- case_543: account_resource_unattributed.
- case_545: account_resource_unattributed.
- case_547: account_resource_unattributed.
- case_549: account_resource_unattributed.

## Controlled Gemini request checks

Original PNG: backup_restore_console_20260429.png, 1800×1150, 155587 bytes, unchanged. The original client used JSON mode, reasoning_effort=low, max_tokens=4000 and a 45-second timeout. The revised production media request omits forced JSON mode and reasoning effort, uses a compact extraction prompt and a 60-second timeout; the fallback order is 3.8 Flash → 3.1 Flash-Lite → Ministral.

- minimal_no_json_mode: gemini/gemini-3.8-flash: HTTP 503, 3.18 seconds (cache hit: False); provider usage: {}.
- minimal_flash_lite: success, 3.92 seconds (cache hit: False); provider usage: {"completion_tokens": 119, "prompt_tokens": 1086, "total_tokens": 1205}.
- text_only_3_8: success, 11.17 seconds (cache hit: False); provider usage: {"completion_tokens": 5, "prompt_tokens": 8, "total_tokens": 101}.
- flash_lite_original_options: success, 2.62 seconds (cache hit: False); provider usage: {"completion_tokens": 148, "prompt_tokens": 1086, "total_tokens": 1337}.
- native_3_8_vision: gemini/gemini-3.8-flash: HTTP transport_error, 30.14 seconds (cache hit: False); provider usage: {}.

Gemini 3.8 text inference succeeded, while its tested image requests failed on both compatibility and native routes. Flash-Lite succeeded on the same PNG with and without the original JSON/reasoning options and recovered the participant email areed1433@gmail.com. These controls do not establish a unique root cause for the 3.8 image failures; a larger timeout or JSON-mode removal is not presented as a proven fix. Production falls back visibly.

## Reproduction

`python3 code/main.py` is the command that generated root output.csv. It replays successful requests from the content cache, calls providers on a cache miss when credentials exist, and emits a loud deterministic fallback only when neither live credentials nor a usable complete cache exists. `--cache-only` requires the complete agent cache and forbids network calls. Budget errors and configured-provider failures remain visible.

Strict/relaxed sample scores are given above. Relaxed attribution permits later ownership evidence only; capture and observation times remain bounded by audit_at for all state assertions and citations. The choice preserves the existing experiment and its higher sample discovery/sequence scores.

# Correctness review — 25 October 2026

Baseline: `00a9eba`. All predictions use participant evidence only; baseline predictions and official labels are read by evaluation code only.

## Changes and regression evidence

1. Restored AGENTS.md byte for byte to acb3dfc. Organizer-file hashes protect AGENTS.md, problem_statement.md and all dataset bytes. No other organizer file was changed.
2. Explicit direct/linking field lists override zero counters and redaction markers; operational event/index/connector/file/collection names are not personal-name fields. Cleared fields and the literal no-direct-identifier marker remain compliant; stable tombstone references are permitted. Regression tests cover surviving user IDs, exposed email/name/phone, nested fields and explicit compliant claims.
3. Retention is checked at audit_at; an expired period or inactive legal hold uses deletion treatment. Missing condition proof stays uncertain and preserves potentially mandatory data; a cited presence check is factual proof of presence, not proof of an unknown retention condition.
4. Every remediated resource has a future verification even if another copy is UNKNOWN. Unknown copies remain diagnostic.
5. PNG subject/resource pairs require OCR corroboration in a local panel or a coherent single-subject screen. A different valid resource/user ID cannot be fuzzy-corrected into the claim. Resource OCR permits one edit, or two edits only with a unique catalog candidate; the catalog alone is never evidence. A cached secondary psm6 OCR pass independently validates a rejected PNG candidate against the same image; it cannot pool a resource from one pass with a subject from another. Typed phone tokens retain their normalization during pair checks. Actual account and security screenshots were re-checked, and synthetic regressions protect both failure modes.
6. Unresolved authorization gets one bounded re-check and is otherwise INCOMPLETE with authorization_unresolved diagnostics, never COMPLETE [].
7. Target-specific auth, entitlement, model, context and malformed-response failures advance to the next provider. Positively identified shared request-shape bugs stop. Provider error bodies are never logged.
8. Missing account attribution and unavailable state enter bounded exact-alias retrieval: at most three searches, six total dispatches, and a separate persistent 12,000-token conservative charge cap inside the global 200,000-token ceiling. Cached interpretations remain reusable after the feature cap. No evidence is invented on exhaustion.

All **94 regression/unit tests pass**. Synthetic regressions cover each finding, including positive controls for valid redaction/anonymization and fuzzy OCR, and zero/exhausted alias budgets.

## Before and after public samples

### Strict

- status_accuracy: 100.00% → **100.00%** (+0.00 percentage points).
- step_accuracy: 61.54% → **61.54%** (+0.00 percentage points).
- field_accuracy: 71.94% → **71.94%** (+0.00 percentage points).
- sequence_accuracy: 31.25% → **31.25%** (+0.00 percentage points).
- unordered_step_f1: 90.76% → **90.76%** (+0.00 percentage points).

### Relaxed

- status_accuracy: 100.00% → **100.00%** (+0.00 percentage points).
- step_accuracy: 68.72% → **68.72%** (+0.00 percentage points).
- field_accuracy: 77.80% → **77.80%** (+0.00 percentage points).
- sequence_accuracy: 40.62% → **40.62%** (+0.00 percentage points).
- unordered_step_f1: 93.15% → **93.15%** (+0.00 percentage points).

## Isolated guard for expanded alias routing

Compared with fixes 1–7 on the same public samples, every status/step/field/sequence/F1 metric is nondecreasing in both modes. The measured arms match, so the feature remains enabled. This is a non-regression result, not proof of an accuracy improvement.

- strict: PASS; first-seven-fixes scores: status_accuracy=100.00%, step_accuracy=61.54%, field_accuracy=71.94%, sequence_accuracy=31.25%, unordered_step_f1=90.76%.
- relaxed: PASS; first-seven-fixes scores: status_accuracy=100.00%, step_accuracy=68.72%, field_accuracy=77.80%, sequence_accuracy=40.62%, unordered_step_f1=93.15%.

## Full 518-row diff

- Changed: **0**; unchanged: **518**; byte-identical: **True**.
- Status mix: {"COMPLETE": 157, "INCOMPLETE": 351, "NOT_APPLICABLE": 10}.

No full-dataset row changed; there are no changed rows requiring a cause assignment.

## Actual execution across the 518 cases

Counts come from invocation/event instrumentation, not from the number of uncertainty flags. A model response replayed from cache counts as model-assisted execution, but not as a new HTTP inference.

- routed_cases: **316**.
- llm_investigator_cases: **7**.
- alias_search_cases: **313**.
- alias_interpretation_cases: **7**.
- any_llm_investigation_cases: **14**.
- new_http_cases: **0**.
- core_model_responses: **15**.
- alias_model_responses: **7**.
- alias_tool_dispatches: **939**.

## Resumed image and identifier checks

- PASS: case_34 again reports account_5762 PRESENT from evidence_04. The pair checker now preserves normalized typed phone tokens when matching spaced OCR.
- PASS: case_45 again verifies audit_record_002 PRESENT from evidence_37. A cached secondary OCR layout reads the exact resource and its subject filter from the same screenshot.
- PASS: explicit identifier-field lists do not classify event_name, index_name, connector_name, file_name or collection_name as personal names; real personal/linking fields and embedded identifiers remain checked.

## Tokens and limits

This review round, including development/sample ablations and full reruns: **27 HTTP attempts**, 23 successes, **17,502 input + 4,075 output = 21,577 measured tokens**. 4 attempts have no reported usage and retain conservative reservations. No measured-token total is invented for them.
Measured paid-equivalent: $0.009182; actual $0 only under the existing free-tier assumption, not billing verification.

- cerebras/gpt-oss-120b: 23 successes; input 17,502, output 4,075, total 21,577.

Alias feature conservative charge: **9,896/12,000 tokens**. This includes unknown failure reservations and may exceed measured alias usage. Overall cumulative per-model totals and unknown reservations are in usage_report.md.

## Interpretation

Relaxed attribution remains the default because it recovers sample-supported ownership links (including the missing strict account check in case_26), while state and citation cutoffs remain strict. It is a disclosed participant-side choice, not a rewrite of organizer availability rules. The empty-evidence convention is likewise documented only in README/decisions: case_02 and case_04 are officially COMPLETE with nonempty verification steps; matching their status with [] does not recover their missing proof. Unlocated copies, unavailable pre-cutoff states and exhausted alias searches remain explicit limitations. No hidden-label full-dataset accuracy is claimed.

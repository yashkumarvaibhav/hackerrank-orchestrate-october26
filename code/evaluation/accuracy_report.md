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

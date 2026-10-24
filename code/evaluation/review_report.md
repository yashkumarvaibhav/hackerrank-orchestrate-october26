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

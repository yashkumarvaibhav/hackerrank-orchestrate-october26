# Public-sample baseline evaluation

## Run and metric definitions

Command: `python3 code/evaluation/main.py`. The engine uses only participant evidence and rules; public expected labels are read by the scorer alone. The Groq layer is stubbed, so these are deterministic-baseline metrics, not model-assisted results. Numeric case ordering is used.

- Status accuracy: correct deletion status / 32 cases.
- Step accuracy: exact seven-field equality at each array position; denominator is the sum of max(expected length, predicted length) per case.
- Field accuracy: equal fields at the same array position, divided by seven times that same step-slot denominator. Missing/extra steps are penalized.
- Sequence accuracy: entire ordered step array exactly equals expected; combined exact also requires correct status.
- Unordered step F1: multiset exact matching excluding step_no, retaining evidence_id; provided to distinguish discovery errors from positional shifts.

## Strict attribution

- Status: **90.62%** (29/32).
- Step accuracy: **59.49%** (116/195 slots).
- Field accuracy: **69.96%**.
- Sequence: **28.12%** (9/32).
- Combined exact case: 28.12%.
- Unordered step F1: 89.27%; precision 98.14%; recall 81.87%.
- Expected steps: 193; predicted steps: 161; uncertain cases: 2.

Per-field positional accuracy: step_no 81.54%; phase 81.03%; system_id 59.49%; resource_id 59.49%; operation 63.59%; state 63.59%; evidence_id 81.03%.

Failure groups overlap; counts below are affected cases, not additive error totals.

- missing_resources_or_attribution: **21 cases**; examples: case_02, case_03, case_04, case_07, case_08, case_09, case_10, case_18.
- artifact_semantics_stub_pending: **6 cases**; examples: case_07, case_08, case_17, case_21, case_24, case_29.
- status_mismatch: **3 cases**; examples: case_02, case_04, case_07.
- state_evidence_unavailable_at_cutoff: **2 cases**; examples: case_07, case_17.
- extra_resources_or_policy_scope: **2 cases**; examples: case_11, case_17.
- citation_mismatch: **1 cases**; examples: case_07.

Status confusion: COMPLETE -> COMPLETE: 8; COMPLETE -> INCOMPLETE: 2; INCOMPLETE -> INCOMPLETE: 21; INCOMPLETE -> COMPLETE: 1.

## Relaxed attribution

- Status: **90.62%** (29/32).
- Step accuracy: **66.67%** (130/195 slots).
- Field accuracy: **75.82%**.
- Sequence: **37.50%** (12/32).
- Combined exact case: 37.50%.
- Unordered step F1: 91.71%; precision 98.22%; recall 86.01%.
- Expected steps: 193; predicted steps: 169; uncertain cases: 2.

Per-field positional accuracy: step_no 85.64%; phase 85.13%; system_id 66.67%; resource_id 66.67%; operation 70.77%; state 70.77%; evidence_id 85.13%.

Failure groups overlap; counts below are affected cases, not additive error totals.

- missing_resources_or_attribution: **18 cases**; examples: case_02, case_03, case_04, case_07, case_08, case_10, case_18, case_20.
- artifact_semantics_stub_pending: **5 cases**; examples: case_07, case_08, case_17, case_21, case_29.
- state_evidence_unavailable_at_cutoff: **4 cases**; examples: case_07, case_17, case_23, case_29.
- status_mismatch: **3 cases**; examples: case_02, case_04, case_07.
- extra_resources_or_policy_scope: **2 cases**; examples: case_11, case_17.
- citation_mismatch: **1 cases**; examples: case_07.

Status confusion: COMPLETE -> COMPLETE: 8; COMPLETE -> INCOMPLETE: 2; INCOMPLETE -> INCOMPLETE: 21; INCOMPLETE -> COMPLETE: 1.

## Changes from the preserved baseline

`baseline_before_workflow.json` preserves the original measured metrics and source hashes. The status-only ablation uses the new status rule with workflow inference and future retained-record obligations disabled; the final run enables both. The prediction engine never reads this baseline or canonical outputs.

1. Status now depends on actual policy violations, with a no-verification guard. Uncertainty no longer changes a verified, violation-free result into INCOMPLETE. The guard remains because a COMPLETE row needs at least one cited verification.
2. Workflow events supply ownership candidates only, never record state. Requests compete inside `[requested_at, reported_at]`. Independent owners eliminate incompatible candidates; occupied primary-profile slots eliminate already-attributed alternatives. For primary profiles the first compatible report boundary is an explicit temporal inference, not a supplied run ID; optional anonymous downstream resources retain all overlapping windows. Non-primary additions require an independently owned primary-event anchor, competing singleton assignments are rejected, and tied candidates remain diagnostic ambiguity. No event result, numeric resource order or case-ID suffix resolves a tie.
3. Known retained resources without cutoff-eligible state can receive future presence checks in an already INCOMPLETE case. These checks have empty citations and do not assert current presence. Later ownership is still relaxed-mode-only; a future source never becomes a COMPLETE citation.
4. The case investigator now receives only unclear intent, conflicting ownership, and artifact-only evidence. Missing IDs, unavailable snapshots, workflow ambiguity without new facts, provisional policy conditions, and deterministic ordering work remain diagnostics. The global cached artifact-reading stub is separate from the case investigation queue.

### Strict: before → after

- status_accuracy: 71.88% → **90.62%** (+18.75 percentage points).
- step_accuracy: 58.76% → **59.49%** (+0.72 percentage points).
- field_accuracy: 68.19% → **69.96%** (+1.77 percentage points).
- sequence_accuracy: 28.12% → **28.12%** (+0.00 percentage points).
- unordered_step_precision: 89.17% → **98.14%** (+8.96 percentage points).
- unordered_step_recall: 72.54% → **81.87%** (+9.33 percentage points).
- unordered_step_f1: 80.00% → **89.27%** (+9.27 percentage points).
- Status-only ablation: status 90.62%; unordered precision 99.36%, recall 80.83%, F1 89.14%.
- Cases routed to investigation: 29 → 2.

Failure-group case counts overlap. Every group from either run is shown:

- artifact_semantics_stub_pending: 6 → **6**.
- citation_mismatch: 6 → **1**.
- extra_resources_or_policy_scope: 1 → **2**.
- missing_resources_or_attribution: 22 → **21**.
- state_evidence_unavailable_at_cutoff: 2 → **2**.
- status_mismatch: 9 → **3**.

Missing exact steps by operation, status-only ablation → final (including citation differences):

- FINDING/support_platform/REPORT_REMAINING_RECORD: 1 → **1**.
- REMEDIATION/support_platform/DELETE_RECORD: 1 → **1**.
- VERIFICATION/account_service/VERIFY_RECORD_ABSENT: 20 → **18**.
- VERIFICATION/analytics_platform/VERIFY_RECORD_ANONYMIZED: 7 → **7**.
- VERIFICATION/security_service/VERIFY_RECORD_PRESENT: 7 → **7**.
- VERIFICATION/support_platform/VERIFY_RECORD_ABSENT: 1 → **1**.

### Relaxed: before → after

- status_accuracy: 78.12% → **90.62%** (+12.50 percentage points).
- step_accuracy: 62.37% → **66.67%** (+4.30 percentage points).
- field_accuracy: 71.50% → **75.82%** (+4.32 percentage points).
- sequence_accuracy: 28.12% → **37.50%** (+9.38 percentage points).
- unordered_step_precision: 94.38% → **98.22%** (+3.85 percentage points).
- unordered_step_recall: 78.24% → **86.01%** (+7.77 percentage points).
- unordered_step_f1: 85.55% → **91.71%** (+6.16 percentage points).
- Status-only ablation: status 90.62%; unordered precision 99.38%, recall 82.38%, F1 90.08%.
- Cases routed to investigation: 29 → 2.

Failure-group case counts overlap. Every group from either run is shown:

- artifact_semantics_stub_pending: 6 → **5**.
- citation_mismatch: 4 → **1**.
- extra_resources_or_policy_scope: 1 → **2**.
- missing_resources_or_attribution: 22 → **18**.
- state_evidence_unavailable_at_cutoff: 7 → **4**.
- status_mismatch: 7 → **3**.

Missing exact steps by operation, status-only ablation → final (including citation differences):

- FINDING/support_platform/REPORT_REMAINING_RECORD: 1 → **1**.
- REMEDIATION/support_platform/DELETE_RECORD: 1 → **1**.
- VERIFICATION/account_service/VERIFY_RECORD_ABSENT: 17 → **15**.
- VERIFICATION/analytics_platform/VERIFY_RECORD_ANONYMIZED: 7 → **7**.
- VERIFICATION/security_service/VERIFY_RECORD_PRESENT: 7 → **2**.
- VERIFICATION/support_platform/VERIFY_RECORD_ABSENT: 1 → **1**.

### Missing security checks: source-level explanation

This audit starts from security checks still missing after the status-only change, so citation changes caused by a corrected status are not mistaken for missing records.

**Strict**: 7 missing checks; capture_after_cutoff: 5; no_participant_reference: 2.

- case_09 / `audit_record_4902`: capture_after_cutoff; cutoff 2026-09-16T09:00:00Z; evidence_06 (observed 2026-09-16T08:52:59Z, captured 2026-09-18T11:55:24Z). After: not_emitted.
- case_18 / `audit_record_6645`: no_participant_reference; cutoff 2026-09-26T11:00:00Z; no participant evidence reference. After: not_emitted.
- case_20 / `audit_record_5569`: no_participant_reference; cutoff 2026-09-26T11:00:00Z; no participant evidence reference. After: not_emitted.
- case_23 / `audit_record_4128`: capture_after_cutoff; cutoff 2026-09-15T12:00:00Z; evidence_02 (observed 2026-09-15T12:00:00Z, captured 2026-09-17T12:00:00Z). After: not_emitted.
- case_24 / `audit_record_7095`: capture_after_cutoff; cutoff 2026-09-15T12:00:00Z; evidence_02 (observed 2026-09-15T12:00:00Z, captured 2026-09-17T12:00:00Z). After: not_emitted.
- case_29 / `audit_record_3954`: capture_after_cutoff; cutoff 2026-09-15T12:00:00Z; evidence_02 (observed 2026-09-15T12:00:00Z, captured 2026-09-17T12:00:00Z). After: not_emitted.
- case_30 / `audit_record_1707`: capture_after_cutoff; cutoff 2026-09-15T12:00:00Z; evidence_02 (observed 2026-09-15T12:00:00Z, captured 2026-09-17T12:00:00Z). After: not_emitted.

**Relaxed**: 7 missing checks; capture_after_cutoff: 5; no_participant_reference: 2.

- case_09 / `audit_record_4902`: capture_after_cutoff; cutoff 2026-09-16T09:00:00Z; evidence_06 (observed 2026-09-16T08:52:59Z, captured 2026-09-18T11:55:24Z). After: future_verification_empty_citation.
- case_18 / `audit_record_6645`: no_participant_reference; cutoff 2026-09-26T11:00:00Z; no participant evidence reference. After: not_emitted.
- case_20 / `audit_record_5569`: no_participant_reference; cutoff 2026-09-26T11:00:00Z; no participant evidence reference. After: not_emitted.
- case_23 / `audit_record_4128`: capture_after_cutoff; cutoff 2026-09-15T12:00:00Z; evidence_02 (observed 2026-09-15T12:00:00Z, captured 2026-09-17T12:00:00Z). After: future_verification_empty_citation.
- case_24 / `audit_record_7095`: capture_after_cutoff; cutoff 2026-09-15T12:00:00Z; evidence_02 (observed 2026-09-15T12:00:00Z, captured 2026-09-17T12:00:00Z). After: future_verification_empty_citation.
- case_29 / `audit_record_3954`: capture_after_cutoff; cutoff 2026-09-15T12:00:00Z; evidence_02 (observed 2026-09-15T12:00:00Z, captured 2026-09-17T12:00:00Z). After: future_verification_empty_citation.
- case_30 / `audit_record_1707`: capture_after_cutoff; cutoff 2026-09-15T12:00:00Z; evidence_02 (observed 2026-09-15T12:00:00Z, captured 2026-09-17T12:00:00Z). After: future_verification_empty_citation.

## Full-dataset investigation routing

Before: 464/518 cases entered investigation; 96 INCOMPLETE rows without findings were measured in the original output at the start of this change.

- Strict: **5/518** routed to investigation; 492 retain diagnostics; 7 INCOMPLETE rows without findings, 7 covered by the no-verification guard. Reasons: artifact_only_evidence: 5.
- Relaxed: **5/518** routed to investigation; 494 retain diagnostics; 3 INCOMPLETE rows without findings, 3 covered by the no-verification guard. Reasons: artifact_only_evidence: 5.

Reducing the queue is not equivalent to resolving all missing evidence. Workflow ambiguity and missing participant records stay diagnostic. Groq remains stubbed, so live calls and tokens are zero. The compact case prompt excludes full workflow/observation dumps. The 200K-token daily budget must still be enforced against real provider usage when live transport is implemented; no quota-capacity claim is made from stub counts.

## Additional participant-created evaluation cases

These fixtures are independent synthetic unit scenarios. Their IDs and expectations occur only in tests/evaluation, never in prediction logic.

- **Later deletion cannot change earlier audit**: A present record before cutoff and an absent readback afterward must remain PRESENT at the earlier audit. Result: PASS.
- **Relaxed ownership does not relax state**: A future ownership link is allowed only in relaxed mode; the same future state remains ineligible. Result: PASS.
- **Permitted tombstone reference**: A stable subject reference with four null direct identifiers is REDACTED; adding an email makes it PRESENT. Result: PASS.
- **Nondeletion with deletion-related words**: Explicit 'do not delete' while requesting information must not authorize deletion. Result: PASS.
- **Spanish deletion request**: A Spanish request to eliminate an account authorizes deletion in the temporary deterministic fallback. Result: PASS.
- **Replica survives primary deletion**: Independent physical copies must preserve both ABSENT primary and PRESENT replica observations. Result: PASS.
- **Bracketed log parsing**: Service, trace and completion event must survive a non-logfmt header. Result: PASS.

## Failures found and improvements made

The first implementation separates lifetime ownership from cutoff-limited observations, joins log start/completion lines across five formats, keeps replicas separate, avoids treating deletion-worker results as state proof, and blocks post-cutoff citations in serialization. No case-to-resource numeric mapping, public-answer lookup, or hidden truth is used.

Remaining missing-resource failures include erased/anonymized records with no participant-visible ownership edge. Typed resource IDs absent from all eligible subject links cannot be recovered safely by guessing. Detailed source selection and historical snapshots can differ from the public canonical citation. PDF/screenshot semantic extraction and uncertain-case tool investigation remain deferred to the requested Groq stubs; local text/OCR extraction is cached.

Status now follows observed violations, with a no-verification guard; missing proof remains a diagnostic rather than a violation. Cases with no available verification can still be INCOMPLETE without findings, explicitly marked status_basis=no_verification_available. Workflow timing is an inference and remains ambiguous where independent evidence cannot resolve owners. Public samples have no NOT_APPLICABLE labels; intent coverage is separately tested with synthetic negative and multilingual requests.

Structured business-category labels are used as the provisional policy condition when shared-context/retention details are absent; those caveats stay in diagnostics and do not alone trigger the investigator or override an otherwise compliant observed state. Review these assumptions before final submission. Full per-case missing/extra steps and uncertainty reasons are in metrics_strict.json and metrics_relaxed.json.

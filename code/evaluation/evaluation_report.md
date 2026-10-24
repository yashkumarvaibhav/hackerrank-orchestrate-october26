# Public-sample evaluation

## Run and metric definitions

Command: `python3 code/evaluation/main.py`. The engine uses only participant evidence and rules; public expected labels are read by the scorer alone. Live providers supply validated facts and semantic intent. Numeric case ordering is used.

- Status accuracy: correct deletion status / 32 cases.
- Step accuracy: exact seven-field equality at each array position; denominator is the sum of max(expected length, predicted length) per case.
- Field accuracy: equal fields at the same array position, divided by seven times that same step-slot denominator. Missing/extra steps are penalized.
- Sequence accuracy: entire ordered step array exactly equals expected; combined exact also requires correct status.
- Unordered step F1: multiset exact matching excluding step_no, retaining evidence_id; provided to distinguish discovery errors from positional shifts.

## Strict attribution

- Status: **93.75%** (30/32).
- Step accuracy: **61.54%** (120/195 slots).
- Field accuracy: **71.94%**.
- Sequence: **31.25%** (10/32).
- Combined exact case: 31.25%.
- Unordered step F1: 90.76%; precision 98.78%; recall 83.94%.
- Expected steps: 193; predicted steps: 164; uncertain cases: 8.

Per-field positional accuracy: step_no 83.08%; phase 83.08%; system_id 61.54%; resource_id 61.54%; operation 65.64%; state 65.64%; evidence_id 83.08%.

Failure groups overlap; counts below are affected cases, not additive error totals.

- missing_resources_or_attribution: **20 cases**; examples: case_02, case_03, case_04, case_08, case_09, case_10, case_18, case_20.
- status_mismatch: **2 cases**; examples: case_02, case_04.
- extra_resources_or_policy_scope: **2 cases**; examples: case_11, case_17.
- state_evidence_unavailable_at_cutoff: **1 cases**; examples: case_17.

Status confusion: COMPLETE -> COMPLETE: 8; COMPLETE -> INCOMPLETE: 2; INCOMPLETE -> INCOMPLETE: 22.

## Relaxed attribution

- Status: **93.75%** (30/32).
- Step accuracy: **68.72%** (134/195 slots).
- Field accuracy: **77.80%**.
- Sequence: **40.62%** (13/32).
- Combined exact case: 40.62%.
- Unordered step F1: 93.15%; precision 98.84%; recall 88.08%.
- Expected steps: 193; predicted steps: 172; uncertain cases: 8.

Per-field positional accuracy: step_no 87.18%; phase 87.18%; system_id 68.72%; resource_id 68.72%; operation 72.82%; state 72.82%; evidence_id 87.18%.

Failure groups overlap; counts below are affected cases, not additive error totals.

- missing_resources_or_attribution: **17 cases**; examples: case_02, case_03, case_04, case_08, case_10, case_18, case_20, case_21.
- state_evidence_unavailable_at_cutoff: **3 cases**; examples: case_17, case_23, case_29.
- status_mismatch: **2 cases**; examples: case_02, case_04.
- extra_resources_or_policy_scope: **2 cases**; examples: case_11, case_17.

Status confusion: COMPLETE -> COMPLETE: 8; COMPLETE -> INCOMPLETE: 2; INCOMPLETE -> INCOMPLETE: 22.

## Additional participant-created evaluation cases

These fixtures are independent synthetic unit scenarios. Their IDs and expectations occur only in tests/evaluation, never in prediction logic.

- **Later deletion cannot change earlier audit**: A present record before cutoff and an absent readback afterward must remain PRESENT at the earlier audit. Result: PASS.
- **Relaxed ownership does not relax state**: A future ownership link is allowed only in relaxed mode; the same future state remains ineligible. Result: PASS.
- **Permitted tombstone reference**: A stable subject reference with four null direct identifiers is REDACTED; adding an email makes it PRESENT. Result: PASS.
- **Nondeletion with deletion-related words**: Explicit 'do not delete' while requesting information must not authorize deletion. Result: PASS.
- **Spanish deletion request**: A Spanish request to eliminate an account authorizes deletion in the temporary deterministic fallback. Result: PASS.
- **Replica survives primary deletion**: Independent physical copies must preserve both ABSENT primary and PRESENT replica observations. Result: PASS.
- **Bracketed log parsing**: Service, trace and completion event must survive a non-logfmt header. Result: PASS.

## Before and after live semantics

- strict status_accuracy: 90.62% → 93.75% (+3.12 percentage points).
- strict step_accuracy: 59.49% → 61.54% (+2.05 percentage points).
- strict field_accuracy: 69.96% → 71.94% (+1.98 percentage points).
- strict sequence_accuracy: 28.12% → 31.25% (+3.12 percentage points).
- strict unordered_step_f1: 89.27% → 90.76% (+1.49 percentage points).
- relaxed status_accuracy: 90.62% → 93.75% (+3.12 percentage points).
- relaxed step_accuracy: 66.67% → 68.72% (+2.05 percentage points).
- relaxed field_accuracy: 75.82% → 77.80% (+1.98 percentage points).
- relaxed sequence_accuracy: 37.50% → 40.62% (+3.12 percentage points).
- relaxed unordered_step_f1: 91.71% → 93.15% (+1.44 percentage points).

## Failures found and improvements made

Vision reads every PNG and each rendered PDF page once per model/prompt/content cache key. Candidate facts are checked against independent local OCR or page text, exact identifiers in the identity directory, source citations and cutoff times. The read-only investigator uses the OpenAI tool-call protocol with at most six calls, then code validates candidates and replans affected cases.

Intent runs on every unique request text with Ministral and a separate Groq comparison. Missing, ambiguous or conflicting outputs and regex disagreements enter investigation. Final status, policy, operation order and serialization remain code-owned. No hidden labels or sample expected steps enter prediction prompts.

Media validation covered 18 image/page units. Code accepted 4 of 37 candidates. Rejected candidates remain unused; source IDs and per-page diagnostics are retained in full_run.json. Rejection counts: category_system_mismatch: 1; identity_not_indexed: 1; no_identifiers: 1; resource_not_in_span: 3; span_not_in_extraction: 27.

Intent comparison over unique texts: {"comparison_regex_disagreements": 7, "comparison_valid": 398, "flagged_texts": 13, "model_disagreements": 5, "primary_regex_disagreements": 0, "primary_valid": 390, "unique_texts": 398}. Unresolved attribution, unavailable pre-cutoff state and rejected unsupported spans remain diagnostics; no resource IDs are guessed.

A first live evaluation exposed an intent-review scope error: deletion-audit confirmation and shared-context redaction requests were incorrectly classified as non-applicable. The intent_review prompt now explains that prior deletion audits and scoped identity removal are applicable; generic access, correction, export and marketing-only requests remain non-deletion. The intermediate measured regression is preserved in intent_scope_regression.json.

Sample metrics do not estimate hidden-label full-dataset accuracy. See usage_report.md for measured calls, token accounting, free-tier cost assumptions and paid-equivalent estimates.

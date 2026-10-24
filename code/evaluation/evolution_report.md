# Plain Python, knowledge and empty-evidence round

Baseline: `0939eac` (before retaining the experiment). Predictions and baseline scores are read by evaluation code only.

## Validation and isolated changes

- Step 1: the plain Python stage split reproduced all 518 output rows byte for byte with keys removed and networking blocked; 73 tests passed. The LangGraph worktree was removed and its branch retained.
- Step 2: 20 source-linked knowledge notes (15 rules, four concepts and the index), zero new dependencies. Live full-dataset and public-sample reruns changed no predictions or metrics; 77 tests passed. The tool schema changed one artifact investigation; its two dispatched tools were search_evidence and list_resources. No live knowledge-tool retrieval occurred, so no policy-retrieval accuracy gain is claimed.
- Step 3: live full-dataset and public-sample reruns completed; 81 tests passed. Applicable cases with no observed violation and no available verification now return COMPLETE with an empty array. Existing evidence/ownership diagnostics remain visible.

## Before and after public-sample metrics

### Strict attribution

- status_accuracy: 93.75% → **100.00%** (+6.25 percentage points).
- step_accuracy: 61.54% → **61.54%** (+0.00 percentage points).
- field_accuracy: 71.94% → **71.94%** (+0.00 percentage points).
- sequence_accuracy: 31.25% → **31.25%** (+0.00 percentage points).
- unordered_step_f1: 90.76% → **90.76%** (+0.00 percentage points).

### Relaxed attribution

- status_accuracy: 93.75% → **100.00%** (+6.25 percentage points).
- step_accuracy: 68.72% → **68.72%** (+0.00 percentage points).
- field_accuracy: 77.80% → **77.80%** (+0.00 percentage points).
- sequence_accuracy: 40.62% → **40.62%** (+0.00 percentage points).
- unordered_step_f1: 93.15% → **93.15%** (+0.00 percentage points).

## Full 518-row diff

- Changed rows: **2**; unchanged rows: **516**.
- Before status mix: {"COMPLETE": 155, "INCOMPLETE": 353, "NOT_APPLICABLE": 10}.
- After status mix: {"COMPLETE": 157, "INCOMPLETE": 351, "NOT_APPLICABLE": 10}.

- case_61: INCOMPLETE → COMPLETE; steps [] → [].
- case_63: INCOMPLETE → COMPLETE; steps [] → [].

## Interpretation and remaining failures

The current baseline contains two no-violation empty predictions, not the three anticipated in the request. The sample status mismatches case_02 and case_04 are fixed, but their official answers include one and two verification steps respectively. Returning COMPLETE with [] does not recover those checks, so sequence, step, field and F1 metrics do not improve. No sample IDs or labels are used in prediction logic. Empty-evidence completion is a status convention, not proof of exhaustive deletion; missing attribution and unavailable pre-cutoff states remain coverage limitations. No hidden full-dataset accuracy is claimed.

Live reruns used the normal provider-enabled agent with cache reuse and the existing 200,000-token run ceiling. The knowledge-schema change made three new successful Cerebras gpt-oss-120b calls: 2,726 input and 203 output tokens (2,929 total). The step-3 status change needed no new provider responses. Existing prices imply $0.001106 paid-equivalent for those new calls, or $0 actual under the configured free-tier assumption. The final full run itself reused cached responses; the cumulative ledger and per-model totals are in usage_report.md.

Architecture choices and alternatives are recorded in [decisions.md](../docs/decisions.md); the archived [LangGraph experiment](../docs/langgraph_ab_report.md) preserves its separate A/B evidence.

"""Public-label scoring is isolated from prediction modules."""
from __future__ import annotations
from typing import Any, TYPE_CHECKING

from collections import Counter
import json

if TYPE_CHECKING:
    from audit.models import Decision, Row


def ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 1.0


def signature(step: dict, numbering: bool = True) -> tuple:
    return tuple((key, json.dumps(value, sort_keys=True)) for key, value in sorted(step.items()) if numbering or key != "step_no")


def evaluate(decisions: list[Decision], expected_rows: list[Row]) -> dict[str, Any]:
    predicted = {d.case_id: d for d in decisions}
    if len(predicted) != len(decisions):
        raise ValueError("Duplicate predictions")
    expected_ids = {r["case_id"] for r in expected_rows}
    if set(predicted) != expected_ids:
        raise ValueError("Evaluation requires exactly the expected case set")
    statuses = sequences = combined = exact_steps = slots = correct_fields = matched = gold_total = pred_total = 0
    field_correct = Counter()
    failure_groups = Counter()
    confusion = Counter()
    details = []
    keys = ["step_no", "phase", "system_id", "resource_id", "operation", "state", "evidence_id"]
    for row in expected_rows:
        decision = predicted[row["case_id"]]
        gold = json.loads(row["steps_json"])
        actual = decision.steps
        status_ok = decision.deletion_status == row["deletion_status"]
        sequence_ok = gold == actual
        statuses += status_ok
        sequences += sequence_ok
        combined += status_ok and sequence_ok
        confusion[row["deletion_status"] + " -> " + decision.deletion_status] += 1
        slots += max(len(gold), len(actual))
        for i in range(max(len(gold), len(actual))):
            g = gold[i] if i < len(gold) else {}
            p = actual[i] if i < len(actual) else {}
            exact_steps += bool(g and g == p)
            for field in keys:
                if field in g and field in p and g[field] == p[field]:
                    correct_fields += 1
                    field_correct[field] += 1
        gc, pc = Counter(signature(s, False) for s in gold), Counter(signature(s, False) for s in actual)
        matched += sum((gc & pc).values())
        gold_total += len(gold)
        pred_total += len(actual)
        missing = [dict(s) for s in gold if signature(s, False) not in pc]
        extra = [dict(s) for s in actual if signature(s, False) not in gc]
        groups = set()
        if not status_ok:
            groups.add("status_mismatch")
        gold_resources = {(s["system_id"], s["resource_id"]) for s in gold}
        actual_resources = {(s["system_id"], s["resource_id"]) for s in actual}
        if gold_resources - actual_resources:
            groups.add("missing_resources_or_attribution")
        if actual_resources - gold_resources:
            groups.add("extra_resources_or_policy_scope")
        for g in gold:
            peers = [p for p in actual if (p["phase"], p["system_id"], p["resource_id"]) == (g["phase"], g["system_id"], g["resource_id"])]
            if peers and all((p["operation"], p["state"]) != (g["operation"], g["state"]) for p in peers):
                groups.add("state_or_policy_operation")
            matching = [p for p in peers if (p["operation"], p["state"]) == (g["operation"], g["state"])]
            if matching and all(p["evidence_id"] != g["evidence_id"] for p in matching):
                groups.add("citation_mismatch")
        if not sequence_ok and gc == pc:
            groups.add("ordering_only")
        if missing or extra:
            if decision.diagnostics.get("pending_artifacts"):
                groups.add("artifact_semantics_stub_pending" if decision.diagnostics.get("llm_intent") == "stub" else "artifact_semantics_pending")
            if any(s.startswith("state_unavailable:") for s in decision.diagnostics.get("uncertainty", [])):
                groups.add("state_evidence_unavailable_at_cutoff")
        failure_groups.update(groups)
        details.append({"case_id": row["case_id"], "expected_status": row["deletion_status"],
            "actual_status": decision.deletion_status, "status_correct": status_ok, "sequence_correct": sequence_ok,
            "groups": sorted(groups), "missing_steps": missing, "extra_steps": extra,
            "uncertainty": decision.diagnostics.get("uncertainty", [])})
    return {"cases": len(expected_rows), "status_correct": statuses, "status_accuracy": ratio(statuses, len(expected_rows)),
        "sequence_correct": sequences, "sequence_accuracy": ratio(sequences, len(expected_rows)),
        "combined_exact_correct": combined, "combined_exact_accuracy": ratio(combined, len(expected_rows)),
        "exact_position_steps": exact_steps, "position_step_slots": slots,
        "step_accuracy": ratio(exact_steps, slots), "field_accuracy": ratio(correct_fields, slots * len(keys)),
        "per_field_accuracy": {k: ratio(field_correct[k], slots) for k in keys},
        "unordered_step_precision": ratio(matched, pred_total), "unordered_step_recall": ratio(matched, gold_total),
        "unordered_step_f1": ratio(2 * matched, pred_total + gold_total),
        "expected_steps": gold_total, "predicted_steps": pred_total,
        "confusion": dict(confusion), "failure_groups": dict(failure_groups.most_common()), "case_details": details}

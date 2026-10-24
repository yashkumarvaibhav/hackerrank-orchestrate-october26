"""Before/after analysis; canonical resource IDs stay inside evaluation code."""
from collections import Counter

METRICS = ["status_accuracy", "step_accuracy", "field_accuracy", "sequence_accuracy",
           "unordered_step_precision", "unordered_step_recall", "unordered_step_f1"]


def compare(before, after):
    return {"metrics": {key: {"before": before[key], "after": after[key], "delta": after[key] - before[key]} for key in METRICS},
        "failure_groups": {key: {"before": before.get("failure_groups", {}).get(key, 0), "after": after.get("failure_groups", {}).get(key, 0)}
            for key in sorted(set(before.get("failure_groups", {})) | set(after.get("failure_groups", {})))},
        "investigations": {"before": before["uncertain_cases"], "after": after["uncertain_cases"]}}


def missing_operations(report):
    return Counter("/".join((step["phase"], step["system_id"], step["operation"]))
        for case in report["case_details"] for step in case["missing_steps"])


def security_audit(engine, status_only, decisions, cases):
    cases = {c["case_id"]: c for c in cases}
    after = {d.case_id: d for d in decisions}
    results = []
    for item in status_only["case_details"]:
        for step in item["missing_steps"]:
            if step["system_id"] != "security_service" or step["operation"] != "VERIFY_RECORD_PRESENT":
                continue
            key = step["system_id"], step["resource_id"]
            observations = engine.index.by_resource.get(key, [])
            cutoff = cases[item["case_id"]]["audit_at"]
            eligible = [o for o in observations if o.eligible(cutoff)]
            if not observations and not engine.index.search(key[1]):
                reason = "no_participant_reference"
            elif observations and not eligible:
                reason = "capture_after_cutoff" if all(o.captured_at > cutoff for o in observations) else "observation_after_cutoff"
            elif eligible:
                reason = "eligible_state_not_attributed_or_recognized"
            else:
                reason = "unparsed_artifact_reference"
            emitted = any(s["system_id"] == key[0] and s["resource_id"] == key[1] and s["operation"] == step["operation"] for s in after[item["case_id"]].steps)
            results.append({"case_id": item["case_id"], "resource_id": key[1], "cause": reason, "audit_at": cutoff,
                "sources": [{"evidence_id": o.evidence_id, "observed_at": o.observed_at, "captured_at": o.captured_at} for o in observations],
                "after": "future_verification_empty_citation" if emitted and after[item["case_id"]].deletion_status == "INCOMPLETE" else "not_emitted"})
    return results


def markdown_changes(comparisons, status_only, security, final_reports):
    lines = ["## Changes from the preserved baseline", "",
        "`baseline_before_workflow.json` preserves the original measured metrics and source hashes. The status-only ablation uses the new status rule with workflow inference and future retained-record obligations disabled; the final run enables both. The prediction engine never reads this baseline or canonical outputs.", "",
        "1. Status now depends on actual policy violations, with a no-verification guard. Uncertainty no longer changes a verified, violation-free result into INCOMPLETE. The guard remains because a COMPLETE row needs at least one cited verification.",
        "2. Workflow events supply ownership candidates only, never record state. Requests compete inside `[requested_at, reported_at]`. Independent owners eliminate incompatible candidates; occupied primary-profile slots eliminate already-attributed alternatives. For primary profiles the first compatible report boundary is an explicit temporal inference, not a supplied run ID; optional anonymous downstream resources retain all overlapping windows. Non-primary additions require an independently owned primary-event anchor, competing singleton assignments are rejected, and tied candidates remain diagnostic ambiguity. No event result, numeric resource order or case-ID suffix resolves a tie.",
        "3. Known retained resources without cutoff-eligible state can receive future presence checks in an already INCOMPLETE case. These checks have empty citations and do not assert current presence. Later ownership is still relaxed-mode-only; a future source never becomes a COMPLETE citation.",
        "4. The case investigator now receives only unclear intent, conflicting ownership, and artifact-only evidence. Missing IDs, unavailable snapshots, workflow ambiguity without new facts, provisional policy conditions, and deterministic ordering work remain diagnostics. The global cached artifact-reading stub is separate from the case investigation queue.", ""]
    for mode, comparison in comparisons.items():
        lines += [f"### {mode.capitalize()}: before → after", ""]
        for metric, values in comparison["metrics"].items():
            lines.append(f"- {metric}: {values['before']:.2%} → **{values['after']:.2%}** ({values['delta']*100:+.2f} percentage points).")
        middle = status_only[mode]
        lines += [f"- Status-only ablation: status {middle['status_accuracy']:.2%}; unordered precision {middle['unordered_step_precision']:.2%}, recall {middle['unordered_step_recall']:.2%}, F1 {middle['unordered_step_f1']:.2%}.",
            f"- Cases routed to investigation: {comparison['investigations']['before']} → {comparison['investigations']['after']}.", "",
            "Failure-group case counts overlap. Every group from either run is shown:", ""]
        for name, counts in comparison["failure_groups"].items():
            lines.append(f"- {name}: {counts['before']} → **{counts['after']}**.")
        old_missing, new_missing = missing_operations(middle), missing_operations(final_reports[mode])
        lines += ["", "Missing exact steps by operation, status-only ablation → final (including citation differences):", ""]
        for name in sorted(set(old_missing) | set(new_missing)):
            lines.append(f"- {name}: {old_missing[name]} → **{new_missing[name]}**.")
        lines += [""]
    lines += ["### Missing security checks: source-level explanation", "",
        "This audit starts from security checks still missing after the status-only change, so citation changes caused by a corrected status are not mistaken for missing records.", ""]
    for mode, records in security.items():
        causes = Counter(r["cause"] for r in records)
        lines += [f"**{mode.capitalize()}**: {len(records)} missing checks; " + "; ".join(f"{k}: {v}" for k, v in sorted(causes.items())) + ".", ""]
        for row in records:
            sources = "; ".join(f"{r['evidence_id']} (observed {r['observed_at']}, captured {r['captured_at']})" for r in row["sources"]) or "no participant evidence reference"
            lines.append(f"- {row['case_id']} / `{row['resource_id']}`: {row['cause']}; cutoff {row['audit_at']}; {sources}. After: {row['after']}.")
        lines += [""]
    return lines

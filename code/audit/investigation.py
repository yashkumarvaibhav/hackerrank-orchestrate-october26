"""Keep missing evidence and deterministic planner work out of the LLM queue."""


def investigation_reasons(diagnostics):
    reasons = set()
    for issue in diagnostics.get("uncertainty", []):
        if issue == "intent_disagreement":
            reasons.add("intent_disagreement")
        elif issue == "intent_uncertain":
            reasons.add("unclear_intent")
        elif issue.startswith("ownership_conflict:") or issue == "identity_ambiguous":
            reasons.add("conflicting_ownership")
    if diagnostics.get("artifact_only_evidence"):
        reasons.add("artifact_only_evidence")
    return sorted(reasons)

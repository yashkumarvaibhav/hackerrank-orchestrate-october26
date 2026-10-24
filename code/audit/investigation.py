"""Route uncertainty to bounded semantic or exact-alias investigation."""


def investigation_reasons(diagnostics, include_gaps=True):
    reasons = set()
    for issue in diagnostics.get("uncertainty", []):
        if include_gaps and issue == "account_resource_unattributed":
            reasons.add("missing_account_attribution")
        elif include_gaps and issue.startswith(("state_unavailable:","state_unknown:")):
            reasons.add("unavailable_state")
        elif issue == "intent_disagreement":
            reasons.add("intent_disagreement")
        elif issue == "intent_uncertain":
            reasons.add("unclear_intent")
        elif issue.startswith("ownership_conflict:") or issue == "identity_ambiguous":
            reasons.add("conflicting_ownership")
    if diagnostics.get("artifact_only_evidence"):
        reasons.add("artifact_only_evidence")
    return sorted(reasons)


def execution_counts(decisions):
    """Count actual per-case execution, including cached model response replay."""
    counts = {name: 0 for name in (
        'routed_cases', 'llm_investigator_cases', 'alias_search_cases',
        'alias_interpretation_cases', 'any_llm_investigation_cases', 'new_http_cases',
        'core_model_responses', 'alias_model_responses', 'alias_tool_dispatches')}
    for decision in decisions:
        inv = decision.diagnostics.get('investigation', {})
        run = inv.get('execution', {})
        alias = inv.get('alias_search', {})
        counts['routed_cases'] += inv.get('status') not in {None, 'not_needed', 'already_investigated'}
        counts['llm_investigator_cases'] += bool(run.get('llm_investigator_ran'))
        counts['alias_search_cases'] += alias.get('tool_calls', 0) > 0
        counts['alias_interpretation_cases'] += bool(alias.get('model_response_used'))
        counts['any_llm_investigation_cases'] += bool(run.get('llm_investigator_ran') or alias.get('model_response_used'))
        counts['new_http_cases'] += run.get('http_attempts', 0) > 0
        counts['core_model_responses'] += run.get('core_model_responses', 0)
        counts['alias_model_responses'] += alias.get('model_responses', 0)
        counts['alias_tool_dispatches'] += alias.get('tool_calls', 0)
    return counts

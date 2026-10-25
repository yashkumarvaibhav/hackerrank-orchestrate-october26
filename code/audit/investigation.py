"""Route uncertainty to bounded semantic or exact-alias investigation."""
from __future__ import annotations
from typing import TYPE_CHECKING
from collections import Counter

if TYPE_CHECKING:
    from .models import Decision



def investigation_reasons(diagnostics: dict, include_gaps: bool = True) -> list[str]:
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
    if diagnostics.get('reviewer_handoff'):
        reasons.add('plan_review_flag')
    return sorted(reasons)


def degraded_cases(decisions: list[Decision]) -> list[dict]:
    """List case/stage failures so an operator can rerun after recovery."""
    result=[]
    for decision in decisions:
        diag=decision.diagnostics
        reviews=[diag.get('plan_review',{})]
        investigations=diag.get('investigation_history',[diag.get('investigation',{})])
        stages=[name for name,items in (('reviewer',reviews),('investigator',investigations))
                if any(item.get('status')=='unavailable' for item in items)]
        failures = diag.get('stage_failures', [])
        stages = list(dict.fromkeys(stages + [item['stage'] for item in failures if item.get('status') == 'unavailable']))
        if stages:
            result.append({'case_id':decision.case_id,'stages':stages,
                           'reasons':[item.get('reason','') for item in reviews+investigations+failures
                                      if item.get('status')=='unavailable']})
    return result


def execution_counts(decisions: list[Decision]) -> dict:
    """Count actual per-case execution, including cached model response replay."""
    counts = {name: 0 for name in (
        'routed_cases', 'llm_investigator_cases', 'alias_search_cases',
        'alias_interpretation_cases', 'any_llm_investigation_cases', 'new_http_cases',
        'core_model_responses', 'alias_model_responses', 'alias_tool_dispatches',
        'reviewer_cases', 'reviewer_flagged_cases', 'reviewer_abstained_cases', 'reviewer_model_responses',
        'reviewer_tool_dispatches', 'reviewer_input_tokens', 'reviewer_output_tokens')}
    counts.update(intent_stage_cases=0, intent_valid_response_cases=0,
                  comparison_valid_response_cases=0, any_postplan_model_cases=0,
                  reviewer_valid_flags=0, reviewer_rejected_flags=0,
                  investigator_tool_dispatches=0, max_case_investigator_dispatches=0,
                  investigator_budget_exhausted_cases=0, reviewer_attempted_cases=0,
                  reviewer_unavailable_cases=0, investigator_unavailable_cases=0)
    counts.update(investigator_invalid_result_cases=0, investigator_invalid_result_attempts=0,
                  investigator_alias_invalid_response_cases=0, investigator_result_status_counts={})
    for decision in decisions:
        intake = decision.diagnostics.get('llm_intent')
        counts['intent_stage_cases'] += isinstance(intake, dict)
        if isinstance(intake, dict):
            counts['intent_valid_response_cases'] += intake.get('primary') is not None
            counts['comparison_valid_response_cases'] += intake.get('comparison') is not None
        inv = decision.diagnostics.get('investigation', {})
        history = decision.diagnostics.get('investigation_history', [inv])
        statuses = [h.get('status') or 'unset' for h in history]
        counts['investigator_result_status_counts'] = dict(Counter(counts['investigator_result_status_counts']) + Counter(statuses))
        invalid = sum(status.startswith('invalid_') or status == 'round_limit' for status in statuses)
        counts['investigator_invalid_result_cases'] += bool(invalid)
        counts['investigator_invalid_result_attempts'] += invalid
        counts['investigator_alias_invalid_response_cases'] += any(
            h.get('alias_search', {}).get('status') == 'alias_search_invalid_response' for h in history)
        dispatches=sum(h.get('tool_calls',0) for h in history)
        counts['investigator_tool_dispatches']+=dispatches
        counts['max_case_investigator_dispatches']=max(counts['max_case_investigator_dispatches'],dispatches)
        counts['investigator_budget_exhausted_cases']+=any(h.get('status')=='case_tool_budget_exhausted' for h in history)
        review = decision.diagnostics.get('plan_review', {})
        review_run = review.get('execution', {})
        counts['reviewer_attempted_cases'] += bool(review)
        counts['reviewer_unavailable_cases'] += review.get('status')=='unavailable'
        counts['investigator_unavailable_cases'] += any(h.get('status')=='unavailable' for h in history)
        counts['reviewer_cases'] += bool(review_run.get('model_responses'))
        counts['reviewer_flagged_cases'] += bool(review.get('handoff'))
        counts['reviewer_abstained_cases'] += review.get('status') == 'abstained'
        counts['reviewer_valid_flags'] += len(review.get('flags', []))
        counts['reviewer_rejected_flags'] += len(review.get('rejected_flags', []))
        for field, value in (('model_responses','model_responses'), ('tool_dispatches','tool_calls'),
                             ('input_tokens','input_tokens'), ('output_tokens','output_tokens')):
            counts['reviewer_'+field] += review.get(value, 0) if field == 'tool_dispatches' else review_run.get(value, 0)
        run = {k: sum(h.get('execution', {}).get(k, 0) for h in history)
               for k in ('llm_investigator_ran','http_attempts','core_model_responses')}
        alias = {k: sum(h.get('alias_search', {}).get(k, 0) for h in history)
                 for k in ('tool_calls','model_response_used','model_responses')}
        counts['routed_cases'] += any(h.get('status') not in {None, 'not_needed', 'already_investigated'} for h in history)
        counts['llm_investigator_cases'] += bool(run.get('llm_investigator_ran'))
        counts['alias_search_cases'] += alias.get('tool_calls', 0) > 0
        counts['alias_interpretation_cases'] += bool(alias.get('model_response_used'))
        counts['any_llm_investigation_cases'] += bool(run.get('llm_investigator_ran') or alias.get('model_response_used'))
        counts['any_postplan_model_cases'] += bool(review_run.get('model_responses') or run.get('llm_investigator_ran') or alias.get('model_response_used'))
        counts['new_http_cases'] += run.get('http_attempts', 0) + review_run.get('http_attempts', 0) > 0
        counts['core_model_responses'] += run.get('core_model_responses', 0)
        counts['alias_model_responses'] += alias.get('model_responses', 0)
        counts['alias_tool_dispatches'] += alias.get('tool_calls', 0)
    return counts

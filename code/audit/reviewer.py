"""Bounded plan review. Its only capability is to hand evidence-linked flags off."""
from __future__ import annotations
from typing import Any, TYPE_CHECKING

import json
from .models import timestamp
from .requests import canonical_json, tool_turn
from .providers import parse_json, GenerationError
from .response_schemas import SCHEMAS, validate_shape

if TYPE_CHECKING:
    from .live import LiveLLM
    from .models import Row
    from .tools import AuditTools

KINDS = {'possible_missing_resource', 'policy_mismatch', 'unsupported_step', 'ok'}
FLAG_FIELDS = {'kind', 'system_id', 'resource_id', 'evidence_ids', 'reason'}


def compact_brief(case: Row, tools: AuditTools, diagnostics: dict, steps: list[dict]) -> dict:
    """Deterministic bounded view; omitted observations remain accessible via tools."""
    observations = diagnostics.get('observations', [])
    categories = sorted({o['category'] for o in observations[:18]})
    rules = getattr(getattr(tools.engine, 'policy', None), 'rules', {}) if hasattr(tools, 'engine') else {}
    future_plan = any(s['phase'] in {'FINDING','REMEDIATION'} for s in steps)
    draft = []
    for step in steps[:36]:
        item = {k:v for k,v in step.items() if k != 'step_no'}
        if future_plan and step['phase'] in {'REMEDIATION','VERIFICATION'}:
            # Avoid asking a small reviewer to infer temporal semantics from an
            # empty citation: a proposed target is explicitly not an observation.
            item['target_state'] = item.pop('state')
            item['timing'] = 'FUTURE_AFTER_REMEDIATION'
        draft.append(item)
    return {
        'case_id': case['case_id'], 'audit_at': case['audit_at'],
        'attribution_mode': tools.mode,
        'identity': {'user_id': diagnostics.get('user_id'), 'aliases': sorted(tools.aliases)[:12]},
        'plan_context': 'Proposed remediation and future checks; target_state is not observed state' if future_plan else 'Current evidence-backed verification',
        'draft_steps': draft,
        'eligible_observations': observations[:18],
        'policy_rules': [rules[c] for c in categories[:8] if c in rules],
        'omitted_policy_categories': categories[8:],
        'omitted_steps': max(0, len(steps)-36), 'omitted_observations': max(0, len(observations)-18),
    }


def validate_flags(value: Any, inspected: dict[str, str], cutoff: str,
                   citation_times: dict[str, str]) -> tuple[list[dict], list[str]]:
    """Reject output injection, unread/future citations and unsupported resource IDs."""
    if not validate_shape(value, SCHEMAS['plan_reviewer']):
        return [], ['invalid_output_shape']
    flags, rejected = [], []
    for flag in value['flags']:
        if not isinstance(flag, dict) or set(flag) != FLAG_FIELDS:
            rejected.append('invalid_flag_shape'); continue
        kind, eids = flag['kind'], flag['evidence_ids']
        if (not isinstance(kind, str) or kind not in KINDS or not isinstance(eids, list) or not eids or len(eids)>6
                or any(not isinstance(e, str) for e in eids)
                or any(not isinstance(flag[k], str) for k in ('system_id','resource_id','reason'))
                or not 1 <= len(flag['reason']) <= 300):
            rejected.append('invalid_flag'); continue
        if any(e not in inspected or e not in citation_times or timestamp(citation_times[e])>timestamp(cutoff) for e in eids):
            rejected.append('unread_or_ineligible_evidence'); continue
        if kind != 'ok':
            rid, system = flag['resource_id'], flag['system_id']
            from .models import RESOURCE
            from .evidence_index import resource_system
            if (not RESOURCE.fullmatch(rid) or resource_system(rid) != system
                    or not any(rid in inspected[e] for e in eids)):
                rejected.append('resource_not_inspected'); continue
        elif flag['system_id'] or flag['resource_id']:
            rejected.append('ok_has_resource'); continue
        if flag not in flags:
            flags.append(flag)
    if any(f['kind'] != 'ok' for f in flags):
        flags = [f for f in flags if f['kind'] != 'ok']
    return flags, rejected


def _remember(value, inspected, tools, case):
    """Bind each complete returned item to its own citation. Another hit in the
    same response cannot lend its resource to this source."""
    if isinstance(value, list):
        for item in value:
            _remember(item, inspected, tools, case)
    elif isinstance(value, dict) and not value.get('truncated'):
        eid = value.get('evidence_id')
        at = tools.engine.citation_times.get(eid)
        if at and timestamp(at)<=timestamp(case['audit_at']):
            inspected[eid] = inspected.get(eid, '') + json.dumps(value, sort_keys=True)
        else:
            for child in value.values():
                _remember(child, inspected, tools, case)


def _dispatch_call(call, count, tools, config, case, inspected, messages, reads):
    """Run one read-only tool call within the dispatch budget; returns the new dispatch count."""
    fn = call.get('function', {})
    try:
        args = json.loads(fn.get('arguments', '{}'))
    except (ValueError, TypeError):
        args = None
    if count >= config.reviewer_max_tool_calls:
        result = {'error': 'Tool budget exhausted; abstain on unsupported flags'}
    else:
        result = tools.dispatch(fn.get('name'), args)
        count += 1
    # Future hits are not exposed to the reviewer, even in relaxed mode.
    if isinstance(result, list):
        result = [h for h in result if h.get('use') != 'ownership_only']
    content = json.dumps(result, ensure_ascii=False, sort_keys=True)
    if len(content)>config.max_tool_chars:
        content = json.dumps({'truncated': True, 'excerpt': content[:config.max_tool_chars]}, ensure_ascii=False)
    _remember(json.loads(content), inspected, tools, case)
    reads.append({'tool': fn.get('name'), 'arguments': args,
                  'evidence_ids': sorted(e for e in inspected if '"'+e+'"' in content)})
    messages.append({'role':'tool', 'tool_call_id':call['id'], 'content':content})
    return count


def review_plan(llm: LiveLLM, case: Row, tools: AuditTools, diagnostics: dict, steps: list[dict]) -> dict:
    config, client = llm.config, llm.client
    brief = compact_brief(case, tools, diagnostics, steps)
    inspected = {}
    for obs in brief['eligible_observations']:
        inspected.setdefault(obs['evidence_id'], '')
        inspected[obs['evidence_id']] += json.dumps(obs, sort_keys=True)
    messages = [{'role': 'system', 'content': llm.prompt('plan_reviewer')},
                {'role': 'user', 'content': canonical_json(brief)}]
    limits = (('reviewer', config.reviewer_token_cap),
              ('reviewer:'+case['case_id']+':'+tools.mode, config.reviewer_case_token_cap))
    count, reads = 0, []
    event_start = len(client.events)
    for round_no in range(config.reviewer_max_tool_calls+1):
        final_turn = count >= config.reviewer_max_tool_calls
        try:
            response = getattr(llm, 'case_complete', client.complete)('reviewer', messages, None if final_turn else tools.schemas(), max_tokens=config.reviewer_max_tokens,
                tool_choice='none' if final_turn else 'auto', token_limits=limits, response_schema=SCHEMAS['plan_reviewer'])
        except GenerationError:
            response=getattr(llm, 'case_complete', client.complete)('reviewer',messages,None,max_tokens=config.reviewer_max_tokens,
                token_limits=limits,response_schema=SCHEMAS['plan_reviewer'])
            final_turn=True
        message = response['choices'][0]['message']
        calls = message.get('tool_calls') or []
        if not calls:
            from .providers import ProviderClient
            if not final_turn and isinstance(client, ProviderClient):
                response = getattr(llm, 'case_complete', client.complete)('reviewer', messages, None, max_tokens=config.reviewer_max_tokens,
                    token_limits=limits, response_schema=SCHEMAS['plan_reviewer'])
                message = response['choices'][0]['message']
            try:
                flags, rejected = validate_flags(parse_json(message.get('content')), inspected, case['audit_at'], tools.engine.citation_times)
            except (ValueError, TypeError):
                flags, rejected = [], ['invalid_json']
            break
        assistant,calls=tool_turn(message,round_no,'r')
        messages.append(assistant)
        for call in calls:
            count = _dispatch_call(call, count, tools, config, case, inspected, messages, reads)
    else:
        flags, rejected = [], ['round_limit']
    events = client.events[event_start:]
    return {'status': 'finished' if flags else 'abstained', 'flags': flags, 'rejected_flags': rejected,
            'handoff': [f for f in flags if f['kind'] != 'ok'], 'tool_calls':count, 'reads':reads,
            'brief': brief if any(f['kind'] != 'ok' for f in flags) else None,
            'inspected_evidence_ids': sorted(inspected),
            'execution': {'model_responses':sum(e['status'] in {'cached','success'} for e in events),
                          'http_attempts':sum(e['status']=='started' for e in events),
                          'cache_hits':sum(e['status']=='cached' for e in events),
                          'input_tokens':sum(e.get('input_tokens') or 0 for e in events if e['status']=='success'),
                          'output_tokens':sum(e.get('output_tokens') or 0 for e in events if e['status']=='success')}}

"""Evidence ledger and non-regression guard for the three agent-design changes.

Run after code/main.py and a sample scoring pass. Only evaluation reads baseline
predictions/public labels; no expected output or baseline enters agent prompts.
"""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import csv
import io
import json
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit.config import Config
from audit.providers import ProviderClient
from evaluation.custom_cases import run_custom_cases
from evaluation.scoring import signature

METRICS = ('status_accuracy','step_accuracy','field_accuracy','sequence_accuracy',
           'unordered_step_f1','unordered_step_precision','unordered_step_recall')
BASELINE = '1935026'


def committed(root, path):
    return subprocess.check_output(['git','show',BASELINE+':'+path], cwd=root, text=True)


def rows(text):
    return {r['case_id']:r for r in csv.DictReader(io.StringIO(text))}


def usage_summary(events):
    latest = {e['attempt_id']:e for e in events if e.get('attempt_id')}
    measured = [e for e in latest.values() if e.get('input_tokens') is not None]
    result = {'http_attempts':len(latest), 'cache_hits':sum(e['status']=='cached' for e in events),
              'input_tokens':sum(e.get('input_tokens') or 0 for e in measured),
              'output_tokens':sum(e.get('output_tokens') or 0 for e in measured),
              'unknown_usage_attempts':sum(e.get('input_tokens') is None for e in latest.values()),
              'paid_equivalent_usd':sum(e.get('paid_equivalent_usd') or 0 for e in measured)}
    result['total_tokens'] = result['input_tokens']+result['output_tokens']
    return result


def response_tokens(config, events):
    """Logical response footprint, including measured tokens in cache replays."""
    total = {'input_tokens':0, 'output_tokens':0, 'responses':0, 'unknown_usage_responses':0}
    for event in events:
        if event['status'] not in {'success','cached'}: continue
        total['responses'] += 1
        if event['status']=='cached':
            path=config.cache_dir/'live'/(event['cache_key']+'.json')
            usage=json.loads(path.read_text()).get('usage',{})
            inp,out=usage.get('prompt_tokens'),usage.get('completion_tokens')
            if type(inp) is int and type(usage.get('total_tokens')) is int:
                out=usage['total_tokens']-inp
        else:
            inp,out=event.get('input_tokens'),event.get('output_tokens')
        if type(inp) is not int or type(out) is not int:
            total['unknown_usage_responses'] += 1
            continue
        total['input_tokens'] += inp; total['output_tokens'] += out
    total['total_tokens']=total['input_tokens']+total['output_tokens']
    return total


def make_report(config, metrics):
    root, folder = config.root, config.root/'code/evaluation'
    previous = {mode:json.loads(committed(root,f'code/evaluation/metrics_{mode}.json')) for mode in metrics}
    guard = {mode:all(report[k]>=previous[mode][k] for k in METRICS) for mode,report in metrics.items()}
    if not all(guard.values()):
        raise ValueError('Public-sample regression: do not retain or publish the changed output')
    old, new = rows(committed(root,'output.csv')), rows((root/'output.csv').read_text())
    cases = rows((root/'dataset/deletion_requests.csv').read_text())
    if set(old)!=set(new) or set(new)!=set(cases) or len(new)!=518:
        raise ValueError('Expected exactly the same 518 case IDs')
    diagnostics = json.loads((folder/'full_run_diagnostics.json').read_text())
    full = json.loads((folder/'full_run.json').read_text())
    old_media=json.loads(committed(root,'code/evaluation/full_run.json'))['semantic_validation']
    def accepted_media_keys(units):
        return {(u['file_id'],u.get('resource_id'),u.get('kind')) for u in units
                if u.get('accepted') and u.get('kind') in {'observation','ownership'}}
    missing_media=accepted_media_keys(old_media)-accepted_media_keys(full['semantic_validation'])
    if missing_media:
        raise ValueError('Previously grounded media observation/link lost: '+str(sorted(missing_media)))
    count = full['investigation_execution']
    investigator_statuses=Counter(h.get('status') or 'unset' for d in diagnostics.values()
        for h in d.get('investigation_history',[d.get('investigation',{})]))
    authorized = sum(r['deletion_status']!='NOT_APPLICABLE' and diagnostics[cid].get('authorization_resolved') is True
                     for cid,r in new.items())
    if count['reviewer_attempted_cases'] != authorized:
        raise ValueError('Every authorized case must attempt review (or explicitly record unavailability)')
    accounting = ProviderClient(config).stats
    events = [json.loads(line) for line in (config.cache_dir/'runs'/config.run_id/'calls.jsonl').read_text().splitlines()]
    # The original full-run marker selects all resumed full attempts, including
    # replay events. Earlier interrupted/development attempts stay in total usage.
    marker = config.cache_dir/'runs'/config.run_id/'full_run_start.json'
    start = json.loads(marker.read_text())['lines'] if marker.exists() else 0
    final_events = [e for e in events[start:] if e.get('scope')=='full']
    reviewer = usage_summary([e for e in final_events if e.get('role')=='reviewer'])
    reviewer_footprint = response_tokens(config,[e for e in final_events if e.get('role')=='reviewer'])
    investigator = usage_summary([e for e in final_events if e.get('role')=='investigator'])
    investigator_footprint = response_tokens(config,[e for e in final_events if e.get('role')=='investigator'])
    final_usage = usage_summary(final_events)
    all_usage = usage_summary(events)
    changes = []
    for cid in sorted(new, key=lambda c:int(c.rsplit('_',1)[1])):
        a,b = old[cid],new[cid]
        if a==b: continue
        before,after = json.loads(a['steps_json']),json.loads(b['steps_json'])
        ac,bc = Counter(signature(s,False) for s in before),Counter(signature(s,False) for s in after)
        additions, removals = bc-ac, ac-bc
        added, removed = [], []
        for step in after:
            key=signature(step,False)
            if additions[key]:
                added.append(step); additions[key]-=1
        for step in before:
            key=signature(step,False)
            if removals[key]:
                removed.append(step); removals[key]-=1
        keys = {(s['system_id'],s['resource_id']) for s in added+removed}
        observations = [o for o in diagnostics[cid].get('observations',[]) if (o['system_id'],o['resource_id']) in keys]
        sources = sorted({s['evidence_id'] for s in added+removed if s['evidence_id']}
                         | {o['evidence_id'] for o in observations}
                         | {eid for key,eids in diagnostics[cid].get('ownership_links',{}).items()
                            if tuple(key.split('/',1)) in keys for eid in eids})
        reasons = []
        for step in removed:
            failures=[u for u in full['semantic_validation'] if u.get('file_id')==step['evidence_id']
                      and u.get('resource_id')==step['resource_id'] and u.get('accepted') is False]
            for failure in failures:
                reasons.append(f"{step['evidence_id']}/{step['resource_id']}: candidate rejected by current validation ({failure['reason']})")
        for o in observations:
            reasons.append(f"{o['system_id']}/{o['resource_id']}: {o['category']} {o['state']} from {o['evidence_id']} "
                           f"(observed {o['observed_at']}, captured {o['captured_at']}, copy {o['copy']})")
        if a['deletion_status']!=b['deletion_status']:
            reasons.append('Status recomputed from validated intent and eligible policy assessments; basis: '+diagnostics[cid]['status_basis'])
            sources.append('dataset/deletion_requests.csv#'+cid+':request_text')
            intake=diagnostics[cid].get('llm_intent',{})
            if isinstance(intake,dict):
                for role in ('primary','comparison'):
                    if intake.get(role): reasons.append('Authorization '+role+': '+json.dumps(intake[role],ensure_ascii=False))
        if not added and not removed:
            reasons.append('Only serialization/order changed; no resource was added or removed')
            sources=sorted(set(sources)|{step['evidence_id'] for step in before+after if step['evidence_id']})
        if not reasons: reasons.append('Code recomputed the plan from the listed eligible evidence; exact source/step changes are listed below')
        if not sources and (added or removed):
            raise ValueError('Changed resource lacks evidence listing: '+cid)
        changes.append({'case_id':cid,'before_status':a['deletion_status'],'after_status':b['deletion_status'],
                        'added':added,'removed':removed,'evidence_ids':sources,'reasons':reasons,
                        'before_steps':before,'after_steps':after,
                        'reviewer_flags':diagnostics[cid].get('plan_review',{}).get('handoff',[])})
    waits=[e for e in final_events if e['status']=='cooldown_wait']
    cooldown_waits={'events':len(waits),'seconds':sum(e['wait_seconds'] for e in waits),
                    'http_attempts':0,'reserved_tokens':0}
    result = {'baseline':BASELINE,'authorized_overall_token_cap':config.token_cap,'decision_run_token_cap':full['usage']['token_cap'],'sample_guard':guard,'sample_metrics':{
        mode:{k:{'before':previous[mode][k],'after':r[k]} for k in METRICS} for mode,r in metrics.items()},
        'changed_rows':len(changes),'unchanged_rows':518-len(changes),'changes':changes,
        'execution':count,'investigator_result_statuses':dict(investigator_statuses),'reviewer_final_usage':reviewer,'reviewer_response_tokens':reviewer_footprint,
        'investigator_final_usage':investigator,'investigator_response_tokens':investigator_footprint,
        'degraded_cases':full.get('degraded_cases',[]),
        'per_provider_accounting':accounting['per_provider'],
        'recovery':full.get('recovery',[]),'cooldown_waits':cooldown_waits,
        'final_run_usage':final_usage,'round_usage':all_usage}
    gate_path=folder/'reproducibility_gate.json'
    if gate_path.exists():
        result['replay_gate']=json.loads(gate_path.read_text())
        result['replay_manifest']=json.loads((root/'code/replay/manifest.json').read_text())
        result['validation']=json.loads((folder/'reproducibility_validation.json').read_text())
    (folder/'agent_design_round.json').write_text(json.dumps(result,indent=2)+'\n')
    lines = ['# Agent design and reproducibility evaluation — 25 October 2026','',f'Baseline: `{BASELINE}`. Prediction code reads participant data only. '
             'Public expected labels and committed baseline predictions are loaded by evaluation alone. '
             'The full 518-case comparison measures change and provenance, not hidden-label accuracy.','',
             '## Sample non-regression guard','',
             'All metrics must be nondecreasing in strict and relaxed modes, including precision so extra steps are penalized. '
             'Status accuracy compares case labels; step/field accuracy uses positional slots with missing/extra slots penalized; '
             'sequence accuracy compares whole ordered arrays. Unordered F1 excludes step_no but preserves evidence_id.','']
    if 'replay_gate' in result:
        manifest=result['replay_manifest']
        lines += ['## Clean-copy reproducibility gate', '',
                  'Baseline 1935026 reproduced the investigator cache-miss crash with exit 1. The corrected default command was tested in two new directories without .env, runtime cache, prior case diagnostics or output.csv, with credentials removed and network blocked.', '']
        for check in result['replay_gate']['runs']:
            lines += [f"- Hash seed {check['hash_seed']}: exit {check['exit_code']}; {check['rows']} rows; byte-identical={check['byte_identical']}; exact input order={check['row_order_matches_requests']}; same semantic request sequence={check['same_successful_request_sequence']}; network attempts={check['network_attempts']}; fresh model calls={check['fresh_model_calls']}; degraded cases={check['degraded_cases']}."]
        lines += ['', f"The replay bundle contains {manifest['requests']} actual response records and reproduces {manifest['successful_responses']} successful semantic requests. It contains no completed decision rows. Bundle SHA-256: `{manifest['bundle_sha256']}`.", '',
                  'A candidate pass exposed one policy/consent conflation. Generic independent consent validation corrected it before publication; the final artifact comes from a complete 518-case pass after that fix, with no selective recovery. Candidate and preliminary costs remain in the round totals below.', '',
                  '## Final public sample metrics', '']
    for mode,r in metrics.items():
        lines += [f'### {mode.capitalize()}: '+('PASS' if guard[mode] else 'FAIL'),'']
        for k in METRICS:
            lines += [f'- {k}: {previous[mode][k]:.2%} → **{r[k]:.2%}**.']
        lines += [f"- Correct statuses: {r['status_correct']}/{r['cases']}; exact sequences: {r['sequence_correct']}/{r['cases']}; "
                  f"expected/predicted steps: {r['expected_steps']}/{r['predicted_steps']}.",'']
    lines += ['## Full 518-row diff','',f'Changed: **{len(changes)}**; unchanged: **{518-len(changes)}**. '
              'Every changed row below lists participant evidence, eligible observation times and the exact step delta. '
              'Future remediation/checks intentionally have empty evidence_id; their supporting current observations are listed separately.','']
    lines += [f"Media guard: all {len(accepted_media_keys(old_media))} previously grounded observations/ownership links are preserved under the current source/OCR validators.",'']
    if full.get('recovery'):
        lines += [f"Targeted recovery: {sum(len(p['case_ids']) for p in full['recovery'])} case executions over {len(full['recovery'])} pass(es); final degraded cases: {len(full.get('degraded_cases',[]))}. Cooldown waits: {cooldown_waits['events']} events, {cooldown_waits['seconds']:.3f} seconds, zero HTTP attempts and zero token reservations.", '']
    if not changes: lines += ['All 518 rows are unchanged; no changed-row evidence ledger is required.','']
    for c in changes:
        lines += [f"### {c['case_id']}: {c['before_status']} → {c['after_status']}",'',
                  '- Evidence inspected for this delta: '+', '.join(c['evidence_ids'])+'.']
        lines += ['- Reason: '+reason+'.' for reason in c['reasons']]
        for direction in ('removed','added'):
            for step in c[direction]:
                lines += [f"- {direction.capitalize()}: `{json.dumps(step,separators=(',',':'))}`."]
        lines += ['- Reviewer handoff flags: `'+json.dumps(c['reviewer_flags'],separators=(',',':'))+'`.','']
    lines += [f"The decision checkpoint used a {full['usage']['token_cap']:,}-token invocation ceiling; final sample verification/reporting uses the authorized {config.token_cap:,} ceiling. Every per-case, reviewer, output and tool cap is unchanged.", '']
    lines += ['## Measured stage participation','',
              'Counts are per case unless explicitly named responses/dispatches/tokens. Cached model responses count as model participation, '
              'with zero fresh inference tokens. Intent/comparison are batched globally; media extraction operates on files, not per-case calls.','']
    lines += [f'- {key}: **{value}**.' for key,value in count.items()]
    lines += ['- Investigator result diagnostics: '+', '.join(f'{k}={v}' for k,v in sorted(investigator_statuses.items()))+'. Invalid JSON candidates are discarded; code retains the validated plan.', '']
    lines += [f"- Global media extraction units: {len([u for u in full['semantic_validation'] if 'accepted_facts' in u])}.",'',
              '## Reviewer and final-run tokens','']
    for label,usage in [('Reviewer in resumed full run',reviewer),('Investigator in resumed full run',investigator),('All stages in resumed full run',final_usage),('This reproducibility round, including preliminary samples',all_usage)]:
        lines += [f"- {label}: {usage['http_attempts']} HTTP attempts; {usage['cache_hits']} replays; "
                  f"{usage['input_tokens']:,} input + {usage['output_tokens']:,} output = {usage['total_tokens']:,} measured tokens; "
                  f"{usage['unknown_usage_attempts']} unknown-usage attempts; paid equivalent ${usage['paid_equivalent_usd']:.6f}."]
    lines += ['', '## Measured versus reserved tokens by provider', '', 'This accounting covers all scopes of logical run reproducible-full-v2, including preliminary samples and the fresh full pass; earlier rounds are excluded.', '']
    for provider,usage in accounting['per_provider'].items():
        lines += [f"- {provider}: measured {usage['input_tokens']:,} input + {usage['output_tokens']:,} output; gross reserved {usage.get('reserved_tokens',0):,}; unsettled reservations {usage.get('unsettled_reserved_tokens',0):,}; charged {usage.get('charged_tokens',0):,}."]
    lines += ['', 'Gross reservations are conservative pre-request bounds; settled successful calls charge actual measured usage. Unknown/failed attempts retain unsettled reservations. Cooldown waits reserve zero tokens and make zero HTTP calls.', '', '## Degraded cases', '']
    degraded=full.get('degraded_cases',[])
    lines += [f"- {d['case_id']}: {', '.join(d['stages'])}; {'; '.join(d['reasons'])}." for d in degraded] if degraded else ['None. Every attempted review/investigation completed without provider-unavailable fallback.']
    lines += ['', f"Investigator logical response footprint including replays: {investigator_footprint['input_tokens']:,} input + {investigator_footprint['output_tokens']:,} output = {investigator_footprint['total_tokens']:,} tokens across {investigator_footprint['responses']} responses.", '']
    budget=json.loads((config.cache_dir/'runs'/config.run_id/'budget.json').read_text())
    lines += [f"- Reviewer logical response footprint including replays: {reviewer_footprint['input_tokens']:,} input + "
              f"{reviewer_footprint['output_tokens']:,} output = {reviewer_footprint['total_tokens']:,} tokens across "
              f"{reviewer_footprint['responses']} responses. Replayed tokens are not new cost."]
    lines += [f"- Reviewer conservative charge: {budget.get('scopes',{}).get('reviewer',0):,}/{config.reviewer_token_cap:,}. "
              f"Global charge: {budget['charged']:,}/{config.token_cap:,}. Unknown error/interrupted attempts retain reservations.",
              '- Reviewer limits: one optional read-only dispatch by default (configuration permits at most two), 600 output tokens per response, 45,000 persistent tokens per case/mode. '
              'Actual API cost is $0 only under the existing free-tier assumption, not billing verification. '
              'Per-model and overall costs/tokens appear in usage_report.md.','',
              '## Additional participant-created cases','']
    custom=run_custom_cases()
    for case in custom:
        lines += [f"- **{case['name']}**: {case['description']} Result: {'PASS' if case['passed'] else 'FAIL'}."]
    lines += ['', 'Reviewer-specific synthetic tests additionally reject unread/future citations, fabricated resources, '
              'status/step injection and unsupported flags, enforce persistent caps with replay, and exercise bounded tool handoff.','',
              '## Failures found, improvements and limits','',
              'Early review responses confused an already-absent record with a pending delete and treated future checks as current claims. '
              'The structured reviewer rules explain compliant states and future plans; no unsupported flag can create a step. '
              'Source references are bound to each inspected item rather than pooled across search hits. '
              'Provider outages preserve the code decision and appear in degraded_cases.json; nested investigation failures remain in the history. '
              'Mistral investigator fallback uses separate required-tool and schema-final turns after an exact replay exposed API error 3051. '
              'An intent correction survives the one new review handoff when authorization first resolves inside investigation. '
              'The investigator receives the same brief with the flags; review-only work uses up to three tool dispatches, with the total including alias retrieval still capped at six. '
              'Review-only flags cannot authorize an intent change. Typed resource-ID constraints and literal local subject extraction preserve media facts; source/OCR pairing remains mandatory. '
              'Provider schemas and local validators reject output-field injection; provider/tool schema restrictions use separate final turns. '
              'Expanded tool contracts made byte-based Groq admission unnecessarily restrictive; estimated TPM admission is separate from full-byte hard-budget reservations.','',
              'Sample non-regression does not establish hidden-label accuracy. Missing attribution and unavailable snapshots remain explicit gaps. '
              'COMPLETE with [] remains the previously documented empty-evidence approximation. Relaxed ownership does not relax observation/citation cutoffs. '
              'Abstention is diagnostic, never a proof of completeness. No organizer-only data, labels or case-family shortcuts are used.','',
              '## Reproduce','',
              '`python3 code/main.py --live --run-id reproducible-full-v2 --token-cap 15000000` generates root output.csv. '
              'Repeat with --cache-only for replay. Run the public evaluator with the same run ID/cap and both attribution modes; '
              'the design-report CLI accepts its saved metrics JSON. Cache content and credentials are not committed.','']
    text='\n'.join(lines)
    (folder/'agent_design_report.md').write_text(text)
    (folder/'evaluation_report.md').write_text(text)
    client=ProviderClient(config)
    client.write_report(folder/'usage_report.md')
    with (folder/'usage_report.md').open('a') as f:
        f.write('\n## Resumed full-dataset run including interrupted attempts\n\n')
        for label,usage in [('All stages',final_usage),('Plan reviewer',reviewer),('Investigator',investigator)]:
            f.write(f"- {label}: {usage['http_attempts']} attempts, {usage['cache_hits']} replays, input {usage['input_tokens']}, "
                    f"output {usage['output_tokens']}, total {usage['total_tokens']}; average {usage['total_tokens']/518:.2f} tokens/request; "
                    f"paid equivalent ${usage['paid_equivalent_usd']:.6f}, ${usage['paid_equivalent_usd']/518:.8f}/request.\n")
        for target in sorted({e['provider']+'/'+e['model'] for e in final_events if 'provider' in e}):
            model_usage=usage_summary([e for e in final_events if e.get('provider','')+'/'+e.get('model','')==target])
            f.write(f"- {target}: {model_usage['http_attempts']} attempts; input {model_usage['input_tokens']}; output {model_usage['output_tokens']}; "
                    f"total {model_usage['total_tokens']}; paid equivalent ${model_usage['paid_equivalent_usd']:.6f}.\n")
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--metrics',type=Path,required=True,help='Saved strict/relaxed public scoring results')
    parser.add_argument('--run-id',default='reproducible-full-v2')
    parser.add_argument('--token-cap',type=int,default=15000000)
    args=parser.parse_args()
    config=Config(live=True,llm_config=Config().root/'code/llm_config.json',run_id=args.run_id,token_cap=args.token_cap)
    r=make_report(config,json.loads(args.metrics.read_text()))
    print(json.dumps({k:v for k,v in r.items() if k not in {'changes','sample_metrics'}},indent=2))

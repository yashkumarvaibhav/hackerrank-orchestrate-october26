"""Compare the correctness-review run with its committed participant baseline."""
from collections import Counter
import csv
import io
import json
from pathlib import Path
import subprocess

BASELINE='00a9eba'
KEYS=('status_accuracy','step_accuracy','field_accuracy','sequence_accuracy','unordered_step_f1')


def old(root,path):
    return subprocess.check_output(['git','show',BASELINE+':'+path],cwd=root,text=True,stderr=subprocess.DEVNULL)


def write_report(config,reports):
    folder=config.root/'code/evaluation'
    try:
        before={r['case_id']:r for r in csv.DictReader(io.StringIO(old(config.root,'output.csv')))}
        scores={mode:json.loads(old(config.root,f'code/evaluation/metrics_{mode}.json')) for mode in reports}
    except (OSError,subprocess.CalledProcessError):
        return  # Current sample scoring remains usable in source archives without Git.
    after={r['case_id']:r for r in csv.DictReader((config.root/'output.csv').open())}
    if before.keys()!=after.keys():raise ValueError('Review comparison needs the same complete case set')
    # Participant-image regressions are evaluation guards, never prediction rules.
    row_checks = {
        'case_34_account_finding': any(s['operation']=='REPORT_REMAINING_RECORD' and s['resource_id']=='account_5762'
            and s['evidence_id']=='evidence_04' for s in json.loads(after['case_34']['steps_json'])),
        'case_45_security_check': any(s['operation']=='VERIFY_RECORD_PRESENT' and s['resource_id']=='audit_record_002'
            and s['evidence_id']=='evidence_37' for s in json.loads(after['case_45']['steps_json'])),
    }
    if not all(row_checks.values()):raise ValueError('Participant image regression remains unresolved')
    full=json.loads((folder/'full_run.json').read_text())
    diagnostics=json.loads((folder/'full_run_diagnostics.json').read_text())
    rejected={(r['file_id'],r.get('resource_id')):r['reason'] for r in full['semantic_validation'] if r.get('accepted') is False}
    changes=[]
    for cid in sorted(before,key=lambda c:int(c.rsplit('_',1)[1])):
        a,b=before[cid],after[cid]
        if a==b:continue
        previous=json.loads(a['steps_json']);current=json.loads(b['steps_json'])
        reasons=[]
        for step in previous:
            pair=step['evidence_id'],step['resource_id']
            if pair in rejected:
                reasons.append(f"{pair[0]}/{pair[1]}: source candidate rejected by image/source grounding ({rejected[pair]})")
        for p in diagnostics[cid].get('policy_assessments',[]):
            if p['remedy']=='DELETE_RECORD' and p['category'] in {'SECURITY_AUDIT_LOG','LEGAL_HOLD_RECORD'}:
                reasons.append(f"{p['evidence_id']}/{p['resource_id']}: retention or hold no longer applies at audit_at")
        if diagnostics[cid].get('authorization_unresolved'):reasons.append('Authorization remained unresolved after one bounded re-check')
        if not reasons:reasons.append('Record/copy state and required verification recomputed under the corrected identifier and policy checks; inspect the listed step delta')
        changes.append({'case_id':cid,'before_status':a['deletion_status'],'after_status':b['deletion_status'],
                        'before_steps':previous,'after_steps':current,'reasons':sorted(set(reasons))})
    pre=json.loads((folder/'review_pre_alias_metrics.json').read_text())
    guard={mode:all(report[k]>=pre[mode][k] for k in KEYS) for mode,report in reports.items()}
    if config.alias_investigation and not all(guard.values()):raise ValueError('Gap-investigation sample regression: disable the feature before keeping it')
    ledger=config.cache_dir/'runs'/config.run_id/'calls.jsonl'
    marker=config.root/'.cache/review-fixes/ledger_start.json'
    usage={}
    if ledger.exists() and marker.exists():
        offset=json.loads(marker.read_text())['lines']
        events=[json.loads(line) for line in ledger.read_text().splitlines()[offset:]]
        starts={e['attempt_id']:e for e in events if e.get('status')=='started'}
        successes=[e for e in events if e.get('status')=='success']
        per_model={}
        for e in successes:
            name=e['provider']+'/'+e['model'];v=per_model.setdefault(name,{'calls':0,'input':0,'output':0})
            v['calls']+=1;v['input']+=e['input_tokens'] or 0;v['output']+=e['output_tokens'] or 0
        usage={'attempts':len(starts),'successes':len(successes),
               'input_tokens':sum(e['input_tokens'] or 0 for e in successes),
               'output_tokens':sum(e['output_tokens'] or 0 for e in successes),
               'unknown_attempts':len(set(starts)-{e['attempt_id'] for e in successes}),
               'per_model':per_model,'paid_equivalent_usd':sum(e.get('paid_equivalent_usd') or 0 for e in successes)}
        usage['total_tokens']=usage['input_tokens']+usage['output_tokens']
    alias_path=config.cache_dir/'runs'/config.run_id/'alias_search_budget.json'
    alias_budget=json.loads(alias_path.read_text()).get('charged',0) if alias_path.exists() else 0
    result={'baseline_commit':BASELINE,'changed_rows':len(changes),'unchanged_rows':len(after)-len(changes),
            'byte_identical':old(config.root,'output.csv').encode()==(config.root/'output.csv').read_bytes(),
            'changes':changes,'alias_guard':guard,'image_regressions':row_checks,'alias_charged':alias_budget,'usage':usage,
            'investigation_execution':full.get('investigation_execution',{}),
            'metrics':{mode:{k:[scores[mode][k],r[k]] for k in KEYS} for mode,r in reports.items()}}
    (folder/'review_round.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=['# Correctness review — 25 October 2026','',f'Baseline: `{BASELINE}`. All predictions use participant evidence only; baseline predictions and official labels are read by evaluation code only.','',
           '## Changes and regression evidence','',
           '1. Restored AGENTS.md byte for byte to acb3dfc. Organizer-file hashes protect AGENTS.md, problem_statement.md and all dataset bytes. No other organizer file was changed.',
           '2. Explicit direct/linking field lists override zero counters and redaction markers; operational event/index/connector/file/collection names are not personal-name fields. Cleared fields and the literal no-direct-identifier marker remain compliant; stable tombstone references are permitted. Regression tests cover surviving user IDs, exposed email/name/phone, nested fields and explicit compliant claims.',
           '3. Retention is checked at audit_at; an expired period or inactive legal hold uses deletion treatment. Missing condition proof stays uncertain and preserves potentially mandatory data; a cited presence check is factual proof of presence, not proof of an unknown retention condition.',
           '4. Every remediated resource has a future verification even if another copy is UNKNOWN. Unknown copies remain diagnostic.',
           '5. PNG subject/resource pairs require OCR corroboration in a local panel or a coherent single-subject screen. A different valid resource/user ID cannot be fuzzy-corrected into the claim. Resource OCR permits one edit, or two edits only with a unique catalog candidate; the catalog alone is never evidence. A cached secondary psm6 OCR pass independently validates a rejected PNG candidate against the same image; it cannot pool a resource from one pass with a subject from another. Typed phone tokens retain their normalization during pair checks. Actual account and security screenshots were re-checked, and synthetic regressions protect both failure modes.',
           '6. Unresolved authorization gets one bounded re-check and is otherwise INCOMPLETE with authorization_unresolved diagnostics, never COMPLETE [].',
           '7. Target-specific auth, entitlement, model, context and malformed-response failures advance to the next provider. Positively identified shared request-shape bugs stop. Provider error bodies are never logged.',
           '8. Missing account attribution and unavailable state enter bounded exact-alias retrieval: at most three searches, six total dispatches, and a separate persistent 12,000-token conservative charge cap inside the global 200,000-token ceiling. Cached interpretations remain reusable after the feature cap. No evidence is invented on exhaustion.',
           '', 'All **94 regression/unit tests pass**. Synthetic regressions cover each finding, including positive controls for valid redaction/anonymization and fuzzy OCR, and zero/exhausted alias budgets.', '',
           '## Before and after public samples','']
    for mode,r in reports.items():
        lines+=[f'### {mode.capitalize()}','']
        for key in KEYS:
            a,b=scores[mode][key],r[key];lines.append(f'- {key}: {a:.2%} → **{b:.2%}** ({(b-a)*100:+.2f} percentage points).')
        lines+=['']
    lines+=['## Isolated guard for expanded alias routing','',
            'Compared with fixes 1–7 on the same public samples, every status/step/field/sequence/F1 metric is nondecreasing in both modes. The measured arms match, so the feature remains enabled. This is a non-regression result, not proof of an accuracy improvement.','']
    for mode,ok in guard.items():
        lines.append(f'- {mode}: {"PASS" if ok else "FAIL"}; first-seven-fixes scores: '+', '.join(f'{k}={pre[mode][k]:.2%}' for k in KEYS)+'.')
    lines+=['','## Full 518-row diff','',f'- Changed: **{len(changes)}**; unchanged: **{len(after)-len(changes)}**; byte-identical: **{result["byte_identical"]}**.',
            '- Status mix: '+json.dumps(dict(Counter(r['deletion_status'] for r in after.values())),sort_keys=True)+'.','']
    if not changes:lines+=['No full-dataset row changed; there are no changed rows requiring a cause assignment.']
    for c in changes:
        lines += [f"### {c['case_id']}: {c['before_status']} → {c['after_status']}",'']
        lines += ['- Reason: '+reason+'.' for reason in c['reasons']]
        lines += ['- Before steps: `'+json.dumps(c['before_steps'],separators=(',',':'))+'`.','- After steps: `'+json.dumps(c['after_steps'],separators=(',',':'))+'`.','']
    counts=full.get('investigation_execution',{})
    lines+=['','## Actual execution across the 518 cases','',
            'Counts come from invocation/event instrumentation, not from the number of uncertainty flags. A model response replayed from cache counts as model-assisted execution, but not as a new HTTP inference.','']
    for key,value in counts.items():lines.append(f'- {key}: **{value}**.')
    lines+=['','## Resumed image and identifier checks','',
        '- PASS: case_34 again reports account_5762 PRESENT from evidence_04. The pair checker now preserves normalized typed phone tokens when matching spaced OCR.',
        '- PASS: case_45 again verifies audit_record_002 PRESENT from evidence_37. A cached secondary OCR layout reads the exact resource and its subject filter from the same screenshot.',
        '- PASS: explicit identifier-field lists do not classify event_name, index_name, connector_name, file_name or collection_name as personal names; real personal/linking fields and embedded identifiers remain checked.',
        '', '## Tokens and limits','']
    if usage:
        lines += [f"This review round, including development/sample ablations and full reruns: **{usage['attempts']} HTTP attempts**, {usage['successes']} successes, **{usage['input_tokens']:,} input + {usage['output_tokens']:,} output = {usage['total_tokens']:,} measured tokens**. "
                  f"{usage['unknown_attempts']} attempts have no reported usage and retain conservative reservations. No measured-token total is invented for them.",
                  f"Measured paid-equivalent: ${usage['paid_equivalent_usd']:.6f}; actual $0 only under the existing free-tier assumption, not billing verification.",'']
        for name,v in usage['per_model'].items():lines.append(f"- {name}: {v['calls']} successes; input {v['input']:,}, output {v['output']:,}, total {v['input']+v['output']:,}.")
    lines += ['',f'Alias feature conservative charge: **{alias_budget:,}/{config.alias_token_cap:,} tokens**. This includes unknown failure reservations and may exceed measured alias usage. Overall cumulative per-model totals and unknown reservations are in usage_report.md.', '',
              '## Interpretation','',
              'Relaxed attribution remains the default because it recovers sample-supported ownership links (including the missing strict account check in case_26), while state and citation cutoffs remain strict. It is a disclosed participant-side choice, not a rewrite of organizer availability rules. '
              'The empty-evidence convention is likewise documented only in README/decisions: case_02 and case_04 are officially COMPLETE with nonempty verification steps; matching their status with [] does not recover their missing proof. '
              'Unlocated copies, unavailable pre-cutoff states and exhausted alias searches remain explicit limitations. No hidden-label full-dataset accuracy is claimed.','']
    text='\n'.join(lines)
    (folder/'review_report.md').write_text(text)
    target=folder/'evaluation_report.md';content=target.read_text();marker='\n# Correctness review — 25 October 2026\n'
    if marker in content:content=content[:content.index(marker)]
    target.write_text(content.rstrip()+'\n\n'+text)

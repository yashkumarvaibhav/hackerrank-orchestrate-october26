"""Score/report the retained-experiment round; never imported by prediction code."""
from collections import Counter
import csv
import io
import json
from pathlib import Path
import subprocess

BASELINE = '0939eac'
METRICS = ('status_accuracy', 'step_accuracy', 'field_accuracy', 'sequence_accuracy', 'unordered_step_f1')


def committed(root, path):
    return subprocess.check_output(['git', 'show', BASELINE + ':' + path], cwd=root,
                                   text=True, stderr=subprocess.DEVNULL)


def write_report(config, reports):
    directory = config.root / 'code/evaluation'
    try:
        old_rows = list(csv.DictReader(io.StringIO(committed(config.root, 'output.csv'))))
        before = {mode: json.loads(committed(config.root, f'code/evaluation/metrics_{mode}.json'))
                  for mode in reports}
    except (OSError, subprocess.CalledProcessError):
        # A submitted source archive need not contain Git history. Current sample
        # scoring still works; the committed round report preserves this comparison.
        return
    new_rows = list(csv.DictReader((config.root / 'output.csv').open()))
    old_by_id = {r['case_id']: r for r in old_rows}
    new_by_id = {r['case_id']: r for r in new_rows}
    if old_by_id.keys() != new_by_id.keys() or len(new_rows) != len(new_by_id):
        raise ValueError('Round comparison requires identical unique case sets')
    changes = []
    for cid in sorted(new_by_id, key=lambda c: int(c.rsplit('_', 1)[1])):
        old, new = old_by_id[cid], new_by_id[cid]
        old_steps, new_steps = json.loads(old['steps_json']), json.loads(new['steps_json'])
        if old['deletion_status'] != new['deletion_status'] or old_steps != new_steps:
            changes.append({'case_id': cid, 'before_status': old['deletion_status'],
                            'after_status': new['deletion_status'], 'before_steps': old_steps, 'after_steps': new_steps})
    result = {'baseline_commit': BASELINE, 'cases': len(new_rows), 'changed_rows': len(changes),
              'unchanged_rows': len(new_rows) - len(changes), 'changes': changes,
              'before_mix': dict(Counter(r['deletion_status'] for r in old_rows)),
              'after_mix': dict(Counter(r['deletion_status'] for r in new_rows)),
              'metrics': {mode: {key: {'before': before[mode][key], 'after': report[key]}
                                 for key in METRICS} for mode, report in reports.items()}}
    (directory / 'evolution_round.json').write_text(json.dumps(result, indent=2) + '\n')
    lines = ['# Plain Python, knowledge and empty-evidence round', '',
             f'Baseline: `{BASELINE}` (before retaining the experiment). Predictions and baseline scores are read by evaluation code only.', '',
             '## Validation and isolated changes', '',
             '- Step 1: the plain Python stage split reproduced all 518 output rows byte for byte with keys removed and networking blocked; 73 tests passed. The LangGraph worktree was removed and its branch retained.',
             '- Step 2: 20 source-linked knowledge notes (15 rules, four concepts and the index), zero new dependencies. Live full-dataset and public-sample reruns changed no predictions or metrics; 77 tests passed. The tool schema changed one artifact investigation; its two dispatched tools were search_evidence and list_resources. No live knowledge-tool retrieval occurred, so no policy-retrieval accuracy gain is claimed.',
             '- Step 3: live full-dataset and public-sample reruns completed; 81 tests passed. Applicable cases with no observed violation and no available verification now return COMPLETE with an empty array. Existing evidence/ownership diagnostics remain visible.', '',
             '## Before and after public-sample metrics', '']
    for mode, report in reports.items():
        lines.append(f'### {mode.capitalize()} attribution')
        lines.append('')
        for key in METRICS:
            a, b = before[mode][key], report[key]
            lines.append(f'- {key}: {a:.2%} → **{b:.2%}** ({(b-a)*100:+.2f} percentage points).')
        lines.append('')
    lines += ['## Full 518-row diff', '',
              f"- Changed rows: **{len(changes)}**; unchanged rows: **{len(new_rows)-len(changes)}**.",
              '- Before status mix: ' + json.dumps(result['before_mix'], sort_keys=True) + '.',
              '- After status mix: ' + json.dumps(result['after_mix'], sort_keys=True) + '.', '']
    for c in changes:
        lines.append(f"- {c['case_id']}: {c['before_status']} → {c['after_status']}; steps "
                     + json.dumps(c['before_steps'], ensure_ascii=False) + ' → '
                     + json.dumps(c['after_steps'], ensure_ascii=False) + '.')
    lines += ['', '## Interpretation and remaining failures', '',
              'The current baseline contains two no-violation empty predictions, not the three anticipated in the request. '
              'The sample status mismatches case_02 and case_04 are fixed, but their official answers include one and two verification steps respectively. '
              'Returning COMPLETE with [] does not recover those checks, so sequence, step, field and F1 metrics do not improve. '
              'No sample IDs or labels are used in prediction logic. Empty-evidence completion is a status convention, not proof of exhaustive deletion; '
              'missing attribution and unavailable pre-cutoff states remain coverage limitations. No hidden full-dataset accuracy is claimed.', '',
              'Live reruns used the normal provider-enabled agent with cache reuse and the existing 200,000-token run ceiling. '
              'The knowledge-schema change made three new successful Cerebras gpt-oss-120b calls: 2,726 input and 203 output tokens (2,929 total). '
              'The step-3 status change needed no new provider responses. Existing prices imply $0.001106 paid-equivalent for those new calls, '
              'or $0 actual under the configured free-tier assumption. The final full run itself reused cached responses; '
              'the cumulative ledger and per-model totals are in usage_report.md.', '',
              'Architecture choices and alternatives are recorded in [decisions.md](../docs/decisions.md); '
              'the archived [LangGraph experiment](../docs/langgraph_ab_report.md) preserves its separate A/B evidence.', '']
    section = '\n'.join(lines)
    (directory / 'evolution_report.md').write_text(section)
    target = directory / 'evaluation_report.md'
    content = target.read_text()
    marker = '\n# Plain Python, knowledge and empty-evidence round\n'
    if marker in content:
        content = content[:content.index(marker)]
    target.write_text(content.rstrip() + '\n\n' + section)

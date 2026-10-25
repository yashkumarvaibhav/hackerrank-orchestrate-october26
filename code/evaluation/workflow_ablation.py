"""Isolate workflow ownership on public samples with live models disabled.

Run: python3 code/evaluation/workflow_ablation.py. Does not rewrite predictions.
"""
from __future__ import annotations
from dataclasses import replace
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit.config import Config
from audit.engine import AuditEngine
from audit.loaders import read_csv
from evaluation.scoring import evaluate


def measure() -> dict:
    engine = AuditEngine(Config(live=False))
    cases = engine.inputs['sample_deletion_requests']
    expected = read_csv(engine.config.dataset / 'sample_output.csv')  # scoring only
    results = {}
    # Retention settings and the evidence index stay fixed; only ownership routing changes.
    for enabled in (False, True):
        engine.config = replace(engine.config, workflow_attribution=enabled)
        results[str(enabled)] = {}
        for mode in ('strict', 'relaxed'):
            score = evaluate(engine.run(cases, mode), expected)
            results[str(enabled)][mode] = {key: score[key] for key in
                ('status_accuracy', 'step_accuracy', 'field_accuracy', 'sequence_accuracy', 'unordered_step_f1')}
    return results


if __name__ == '__main__':
    print(json.dumps(measure(), indent=2))

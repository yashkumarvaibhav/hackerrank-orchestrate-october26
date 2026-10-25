"""Source-linked policy notes; a strict JSON-valued YAML subset needs no dependency.

The CSV remains authoritative. Notes are interpretation, never resource evidence.
Only explicitly indexed topic IDs can be read; callers cannot supply paths.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from pathlib import Path
import json

if TYPE_CHECKING:
    from .models import Row


def read_note(path: Path) -> dict:
    text = path.read_text(encoding='utf-8')
    parts = text.split('---\n', 2)
    if len(parts) != 3 or parts[0]:
        raise ValueError('Knowledge note requires YAML frontmatter')
    metadata = {}
    for line in parts[1].splitlines():
        key, sep, value = line.partition(':')
        if not sep or key in metadata:
            raise ValueError('Invalid knowledge frontmatter')
        # JSON scalar/array/object values are also valid YAML. Do not execute YAML tags.
        metadata[key] = json.loads(value.strip())
    if not isinstance(metadata.get('type'), str) or not isinstance(metadata.get('sources'), list) or not metadata['sources']:
        raise ValueError('Knowledge note needs type and sources')
    if not all(isinstance(source, str) for source in metadata['sources']):
        raise ValueError('Knowledge sources must be strings')
    return {**metadata, 'content': parts[2].strip()}


class KnowledgeBundle:
    def __init__(self, directory: Path, rules: list[Row]) -> None:
        directory = Path(directory)
        self.notes = {p.stem: read_note(p) for p in sorted(directory.glob('*.md'))}
        self.rules = {r['rule_id']: dict(r) for r in rules}
        snapshots = {}
        for topic, note in self.notes.items():
            if note['type'] == 'policy_rule':
                rule = note.get('rule')
                if not isinstance(rule, dict) or rule.get('rule_id') in snapshots:
                    raise ValueError('Missing or duplicate knowledge rule')
                snapshots[rule['rule_id']] = rule
                if note['sources'] != ['dataset/deletion_rules.csv#' + rule['rule_id']]:
                    raise ValueError('Knowledge rule source disagrees with CSV')
            for rule_id in note.get('rule_ids', []):
                if rule_id not in self.rules:
                    raise ValueError('Unknown knowledge rule reference')
        if snapshots != self.rules:
            raise ValueError('Knowledge bundle disagrees with deletion_rules.csv')
        if 'index' not in self.notes:
            raise ValueError('Knowledge index is missing')
        expected_topics = sorted(set(self.notes) - {'index'})
        if self.notes['index'].get('topics') != expected_topics:
            raise ValueError('Knowledge index must list every concept exactly once')
        for topic in expected_topics:
            if f']({topic}.md)' not in self.notes['index']['content']:
                raise ValueError('Knowledge index link is missing')

    def read(self, topic: str) -> dict:
        note = self.notes.get(topic)
        if note is None:
            return {'error': 'Unknown knowledge topic; read index for available topics'}
        rule_ids = note.get('rule_ids', [])
        if note.get('rule'):
            rule_ids = [note['rule']['rule_id']]
        return {'topic': topic, 'type': note['type'], 'sources': note['sources'],
                'content': note['content'], 'authoritative_rules': [self.rules[rid] for rid in rule_ids],
                'use': 'Policy interpretation only; not evidence of resource state or ownership'}

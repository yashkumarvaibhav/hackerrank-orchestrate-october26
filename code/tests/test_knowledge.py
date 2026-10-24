"""Keep policy notes aligned with the participant CSV and the tool read-only."""
import csv
import json
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit.config import Config
from audit.knowledge import KnowledgeBundle
from audit.tools import AuditTools

ROOT=Path(__file__).resolve().parents[2]


class KnowledgeTests(unittest.TestCase):
    def rules(self):
        with (ROOT/'dataset/deletion_rules.csv').open() as f:return list(csv.DictReader(f))

    def test_every_csv_rule_exactly_matches_bundle_and_index(self):
        bundle=KnowledgeBundle(ROOT/'code/knowledge',self.rules())
        self.assertEqual(len(bundle.rules),15)
        self.assertEqual(len(bundle.notes),20)
        for rule in self.rules():
            self.assertEqual(bundle.read(rule['rule_id'])['authoritative_rules'],[rule])

    def test_changed_csv_action_or_condition_fails_validation(self):
        for field in ('required_action','condition'):
            rules=self.rules();rules[0][field]='CHANGED'
            with self.subTest(field=field), self.assertRaisesRegex(ValueError,'disagrees'):
                KnowledgeBundle(ROOT/'code/knowledge',rules)

    def test_changed_note_rule_and_removed_note_fail_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'knowledge';shutil.copytree(ROOT/'code/knowledge',folder)
            p=folder/'rule_01.md';original=p.read_text();p.write_text(original.replace('"DELETE"','"RETAIN"'))
            with self.assertRaisesRegex(ValueError,'disagrees'):KnowledgeBundle(folder,self.rules())
            p.unlink()
            with self.assertRaisesRegex(ValueError,'disagrees'):KnowledgeBundle(folder,self.rules())

    def test_read_only_tool_rejects_paths_unknown_topics_and_writes(self):
        engine=SimpleNamespace(config=Config(),inputs={'deletion_rules':self.rules()})
        tools=AuditTools(engine,{},set(),set(),'strict')
        before={p:p.read_bytes() for p in (ROOT/'code/knowledge').glob('*.md')}
        self.assertEqual(tools.dispatch('read_knowledge',{'topic':'rule_15'})['authoritative_rules'][0]['required_action'],'REDACT')
        for topic in ('../.env','../../dataset/sample_output.csv','unknown'):
            self.assertIn('error',tools.dispatch('read_knowledge',{'topic':topic}))
        self.assertIn('error',tools.dispatch('read_knowledge',{'topic':'index','content':'write'}))
        self.assertIn('error',tools.dispatch('write_knowledge',{'topic':'index'}))
        self.assertEqual(before,{p:p.read_bytes() for p in before})


if __name__=='__main__':unittest.main()

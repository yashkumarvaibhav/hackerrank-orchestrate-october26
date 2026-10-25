"""Regression cases from the final read-only submission review."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit.config import Config
from audit.engine import AuditEngine
from audit.models import Observation
from audit.policy import Policy
from audit.serializer import validate

AT = '2026-10-01T00:00:00Z'


class SubmissionFixes(unittest.TestCase):
    def test_intent_comparison_and_media_outages_are_selected_until_recovered(self):
        import io
        import json
        from contextlib import redirect_stderr
        from tempfile import TemporaryDirectory
        from audit.live import LiveLLM
        from audit.providers import ProviderError
        from audit.investigation import degraded_cases
        text = 'Please delete my account'
        case = {'case_id': 'fixture_1', 'email': 'fictional@example.test', 'request_text': text,
                'audit_at': AT, 'requested_at': AT, 'reported_at': AT}
        inputs = {'deletion_requests': [case], 'sample_deletion_requests': [], 'user_audit_log': [],
                  'system_activity': [], 'deletion_rules': [],
                  'user_identities': [{'user_id': 'user_900001', 'email': case['email'], 'phone': '',
                                       'email_hash': '', 'updated_at': AT}],
                  'evidence_files': [{'file_id': 'image', 'file_path': 'evidence/fixture.png', 'captured_at': AT}]}
        for failed_stage in ('intent', 'comparison', 'media'):
            with self.subTest(stage=failed_stage), TemporaryDirectory() as tmp:
                root = Path(tmp)
                image = root/'dataset/evidence/fixture.png'
                image.parent.mkdir(parents=True); image.write_bytes(b'fixture')
                llm = object.__new__(LiveLLM)
                llm.config = Config(root=root, live=True); llm.intents = {}; llm.intent_diagnostics = []
                llm.prompt = lambda name: name
                failing = {failed_stage}
                def complete(role, messages, *args, **kwargs):
                    if role in failing:
                        raise ProviderError('fixture outage')
                    if role in ('intent', 'comparison'):
                        value = {'items': [{'id': key, 'authorized': True, 'quote': request}
                                           for key, request in json.loads(messages[-1]['content']).items()]}
                    else:
                        value = {'flags': []} if role == 'reviewer' else {'facts': []}
                    return {'choices': [{'message': {'content': json.dumps(value)}}]}
                llm.client = SimpleNamespace(events=[], complete=complete)
                with patch('audit.engine.load_inputs', return_value=inputs), patch('audit.live.LiveLLM', return_value=llm), \
                     patch('audit.evidence_index.EvidenceIndex._extract_text', return_value='fixture text'), redirect_stderr(io.StringIO()):
                    failed = AuditEngine(llm.config).audit(case)
                    selected = degraded_cases([failed])
                    self.assertEqual(selected[0]['case_id'], case['case_id'])
                    self.assertEqual(selected[0]['stages'], [failed_stage])
                    failing.clear()
                    recovered = AuditEngine(llm.config).audit(case)
                    self.assertEqual(degraded_cases([recovered]), [])

    def test_missing_manifest_files_warn_and_preserve_other_evidence(self):
        import io
        from contextlib import redirect_stderr
        from tempfile import TemporaryDirectory
        from audit.evidence_index import EvidenceIndex
        for live in (False, True):
            with self.subTest(live=live), TemporaryDirectory() as tmp:
                root = Path(tmp)
                directory = root/'dataset/evidence'
                directory.mkdir(parents=True)
                (directory/'available.json').write_text('{"records": []}')
                rows = [{'file_id': suffix, 'file_path': 'evidence/missing.'+suffix, 'captured_at': AT}
                        for suffix in ('json', 'sql', 'log', 'txt', 'pdf', 'png')]
                rows.append({'file_id': 'available', 'file_path': 'evidence/available.json', 'captured_at': AT})
                warning = io.StringIO()
                with redirect_stderr(warning):
                    index = EvidenceIndex(Config(root=root, live=live),
                        {'system_activity': [], 'evidence_files': rows}, SimpleNamespace())
                self.assertEqual({e['file_id'] for e in index.extraction_errors}, {'json', 'sql', 'log', 'txt', 'pdf', 'png'})
                self.assertEqual(warning.getvalue().count('EVIDENCE FILE UNAVAILABLE'), 6)
                self.assertIn('available', index.documents)
                self.assertEqual(index.documents['png'], '')

    def test_strict_aliases_exclude_future_changes_but_relaxed_is_unchanged(self):
        from audit.identity import IdentityIndex
        identities = [{'user_id': 'user_900001', 'email': 'final@example.test', 'phone': '',
                       'email_hash': '', 'updated_at': '2026-10-20T00:00:00Z'}]
        history = [{'user_id': 'user_900001', 'old_value': 'initial@example.test',
                    'new_value': 'middle@example.test', 'event_time': '2026-10-10T00:00:00Z'},
                   {'user_id': 'user_900001', 'old_value': 'middle@example.test',
                    'new_value': 'final@example.test', 'event_time': '2026-10-20T00:00:00Z'}]
        identity = IdentityIndex(identities, history)
        self.assertIsNone(identity.resolve('middle@example.test', AT, 'strict')[0])
        self.assertEqual(identity.aliases('user_900001', AT, 'strict'), {'user:user_900001'})
        self.assertEqual(identity.aliases('user_900001', AT, 'relaxed'),
                         {'user:user_900001', 'email:initial@example.test', 'email:middle@example.test', 'email:final@example.test'})
        self.assertEqual(identity.resolve('middle@example.test', '2026-10-10T00:00:00Z', 'strict')[0], 'user_900001')
        self.assertNotIn('email:final@example.test', identity.aliases('user_900001', '2026-10-15T00:00:00Z', 'strict'))

    def test_malformed_provider_bodies_fall_back_without_caching(self):
        import io
        import json
        import os
        from tempfile import TemporaryDirectory
        from audit.providers import ProviderClient, ProviderError
        valid = {'choices': [{'message': {'content': '{}'}}],
                 'usage': {'prompt_tokens': 1, 'completion_tokens': 1}}
        malformed = [[], None, {}, {'choices': []}, {'choices': [{}]},
                     {'choices': [{'message': None}]}, {'choices': [{'message': 'bad'}]},
                     {**valid, 'usage': None}, {**valid, 'usage': {'completion_tokens': 'bad'}}]
        for bad in malformed:
            with self.subTest(body=bad), TemporaryDirectory() as tmp, patch.dict(os.environ, {
                    'MISTRAL_API_KEY': 'fixture', 'GROQ_API_KEY': 'fixture'}):
                responses = iter([bad, valid])
                client = ProviderClient(Config(root=Path(tmp)),
                    opener=lambda *a, **k: io.BytesIO(json.dumps(next(responses)).encode()))
                self.assertEqual(client.complete('intent', [{'role': 'user', 'content': 'fixture'}])['choices'], valid['choices'])
                cached = list((client.config.cache_dir/'live').glob('*.json'))
                self.assertEqual(len(cached), 1)
                self.assertEqual(json.loads(cached[0].read_text())['choices'], valid['choices'])
                self.assertTrue(any(e['status'] == 'invalid_response' for e in client.events))
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {'MISTRAL_API_KEY': 'fixture', 'GROQ_API_KEY': 'fixture'}):
            client = ProviderClient(Config(root=Path(tmp)), opener=lambda *a, **k: io.BytesIO(b'null'))
            with self.assertRaises(ProviderError):
                client.complete('intent', [{'role': 'user', 'content': 'fixture'}])
            self.assertFalse(list(client.config.cache_dir.rglob('requests/*.json')))
            self.assertFalse(list(client.config.cache_dir.rglob('live/*.json')))

    def test_dependencies_override_operation_order_and_survive_serialization(self):
        from audit.evidence_index import EvidenceIndex
        from collections import defaultdict
        index = object.__new__(EvidenceIndex)
        index.by_resource = defaultdict(list); index.links = []; index.edges = []
        row = {'file_id': 'fixture', 'captured_at': AT}
        index.add({'resource_id': 'account_900001'}, 'account_service', 'USER_PROFILE', row, 'fixture')
        index.add({'resource_id': 'support_900001', 'email': 'fictional@example.test',
                   'source_resource_id': 'account_900001'}, 'support_platform', 'SUPPORT_MESSAGE', row, 'fixture')
        index.add({'resource_id': 'data_flow_900001', 'enabled': True}, 'integration_service', 'DATA_FLOW', row, 'fixture')
        engine = object.__new__(AuditEngine)
        engine.index = index
        engine.policy = Policy([{'data_category': 'USER_PROFILE', 'required_action': 'DELETE'},
                                {'data_category': 'SUPPORT_MESSAGE', 'required_action': 'REDACT'}])
        state = {'case': {'case_id': 'fixture_1', 'audit_at': AT}, 'diagnostics': {'uncertainty': []},
                 'observations': [o for copies in index.by_resource.values() for o in copies], 'obligations': []}
        engine.stage_plan(state)
        decision = state['decision']
        self.assertEqual([s['operation'] for s in decision.steps if s['phase'] == 'REMEDIATION'],
                         ['DISABLE_DATA_FLOW', 'REDACT_RECORD', 'DELETE_RECORD'])
        validate(decision, state['case'], {'fixture': AT})
        # A future edge cannot reorder a plan at an earlier audit.
        engine.index.edges = [(d, s, '2026-10-02T00:00:00Z', c, e) for d, s, _, c, e in index.edges]
        state['diagnostics'] = {'uncertainty': []}
        engine.stage_plan(state)
        self.assertEqual([s['operation'] for s in state['decision'].steps if s['phase'] == 'REMEDIATION'],
                         ['DISABLE_DATA_FLOW', 'DELETE_RECORD', 'REDACT_RECORD'])


if __name__ == '__main__':
    unittest.main()

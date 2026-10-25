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

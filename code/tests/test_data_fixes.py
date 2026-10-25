"""Real participant-artifact regressions from the final data review."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit.config import Config
from audit.evidence_index import EvidenceIndex
from audit.loaders import read_csv
from audit.models import Observation
from audit.planner import plan
from audit.policy import Policy
from audit.serializer import validate


class DataFixes(unittest.TestCase):
    def test_invalid_investigator_results_are_counted_separately_from_outages(self):
        import copy
        from audit.investigation import execution_counts, degraded_cases
        from audit.models import Decision
        decisions = [Decision('invalid', 'COMPLETE', [], {'investigation_history': [
            {'status': 'invalid_json'}, {'status': 'finished'}]}),
            Decision('outage', 'INCOMPLETE', [], {'investigation': {'status': 'unavailable'}}),
            Decision('rounds', 'COMPLETE', [], {'investigation': {'status': 'round_limit'}}),
            Decision('alias', 'COMPLETE', [], {'investigation': {'status': 'alias_only',
                'alias_search': {'status': 'alias_search_invalid_response'}}})]
        before = copy.deepcopy(decisions)
        counts = execution_counts(decisions)
        self.assertEqual(counts['investigator_invalid_result_cases'], 2)
        self.assertEqual(counts['investigator_invalid_result_attempts'], 2)
        self.assertEqual(counts['investigator_alias_invalid_response_cases'], 1)
        self.assertEqual(counts['investigator_result_status_counts']['invalid_json'], 1)
        self.assertEqual(counts['investigator_unavailable_cases'], 1)
        self.assertEqual([r['case_id'] for r in degraded_cases(decisions)], ['outage'])
        self.assertEqual(decisions, before)

    def test_real_escaped_log_message_preserves_redaction_quotes(self):
        from audit.state import infer_state
        dataset = Config().dataset
        row = next(r for r in read_csv(dataset/'evidence_files.csv')
                   if r['file_path'].endswith('cloud_runtime_export_us_west_20260608.log'))
        line = (dataset/row['file_path']).read_text().splitlines()[23]
        at, record = EvidenceIndex.parse_log(line)
        self.assertEqual(record['resource_id'], 'support_9996')
        self.assertEqual(record['message_text'], '[REDACTED]')
        self.assertEqual(infer_state('SUPPORT_MESSAGE', record), 'REDACTED')
        index = EvidenceIndex(Config(), {'system_activity': [], 'evidence_files': [row]}, SimpleNamespace())
        observation = next(o for o in index.by_resource['support_platform', 'support_9996'] if o.location == 'line:24')
        self.assertEqual(observation.state, 'REDACTED')
        self.assertEqual(observation.evidence_id, row['file_id'])
        self.assertEqual(observation.observed_at, at)

    def test_real_retained_order_record_has_cutoff_aware_presence_checks(self):
        dataset = Config().dataset
        row = next(r for r in read_csv(dataset/'evidence_files.csv')
                   if r['file_path'].endswith('customer_data_snapshot_bundle_20260223.json'))
        index = EvidenceIndex(Config(), {'system_activity': [], 'evidence_files': [row]}, SimpleNamespace())
        observation = index.by_resource['legal_service', 'legal_hold_4743'][0]
        self.assertEqual(observation.category, 'LEGAL_HOLD_RECORD')
        self.assertIn('user:user_471', observation.subject_tokens)
        self.assertEqual(observation.data['retained_until'], '2033-12-31T23:59:59Z')
        policy = Policy(read_csv(dataset/'deletion_rules.csv'))
        case = {'case_id': 'fixture', 'audit_at': row['captured_at']}
        self.assertIs(policy.assess(observation, case['audit_at'])[0], False)
        complete = plan(case, [observation], policy, {'uncertainty': []})
        self.assertEqual(complete.deletion_status, 'COMPLETE')
        self.assertEqual(complete.steps[0]['operation'], 'VERIFY_RECORD_PRESENT')
        self.assertEqual(complete.steps[0]['evidence_id'], row['file_id'])
        validate(complete, case, {row['file_id']: row['captured_at']})
        present = Observation('account_service', 'account_900001', 'USER_PROFILE', 'PRESENT',
                              row['file_id'], row['captured_at'], row['captured_at'], 'fixture')
        incomplete = plan(case, [observation, present], policy, {'uncertainty': []})
        self.assertEqual(incomplete.deletion_status, 'INCOMPLETE')
        retained_check = next(s for s in incomplete.steps if s['resource_id'] == observation.resource_id)
        self.assertEqual(retained_check['operation'], 'VERIFY_RECORD_PRESENT')
        self.assertEqual(retained_check['evidence_id'], '')
        validate(incomplete, case, {row['file_id']: row['captured_at']})
        self.assertEqual(policy.assess(observation, '2034-01-01T00:00:00Z')[2], 'DELETE_RECORD')
        released = replace(observation, data={**observation.data, 'legal_hold_active': False})
        self.assertEqual(policy.assess(released, case['audit_at'])[2], 'DELETE_RECORD')


if __name__ == '__main__':
    unittest.main()

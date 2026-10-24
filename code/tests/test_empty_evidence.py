"""General empty-evidence rule; no sample IDs or labels enter prediction logic."""
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit.models import Decision, Observation
from audit.policy import Policy
from audit.planner import plan
from audit.serializer import validate, write_output

AT='2026-01-01T00:00:00Z'
CASE={'case_id':'fixture_900001','audit_at':AT}


class EmptyEvidenceTests(unittest.TestCase):
    def test_empty_complete_serializes_and_preserves_diagnostic_gaps(self):
        d=plan(CASE,[],Policy([]),{'uncertainty':['account_resource_unattributed']})
        self.assertEqual((d.deletion_status,d.steps),('COMPLETE',[]))
        self.assertIn('account_resource_unattributed',d.diagnostics['uncertainty'])
        validate(d,CASE,{})
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'output.csv';write_output(p,[d],[CASE],{})
            self.assertIn('fixture_900001,COMPLETE,[]',p.read_text())

    def test_unobserved_retention_obligation_does_not_manufacture_a_check(self):
        policy=Policy([{'data_category':'SECURITY_AUDIT_LOG','required_action':'RETAIN'}])
        d=plan(CASE,[],policy,{'uncertainty':['state_unavailable:security_service/audit_record_900001']},
               [(('security_service','audit_record_900001'),'SECURITY_AUDIT_LOG')])
        self.assertEqual((d.deletion_status,d.steps),('COMPLETE',[]))

    def test_known_violation_remains_incomplete_with_future_checks(self):
        obs=Observation('account_service','account_900001','USER_PROFILE','PRESENT','fixture_source',AT,AT,'fixture')
        d=plan(CASE,[obs],Policy([{'data_category':'USER_PROFILE','required_action':'DELETE'}]),{'uncertainty':[]})
        self.assertEqual(d.deletion_status,'INCOMPLETE')
        self.assertEqual([s['phase'] for s in d.steps],['FINDING','REMEDIATION','VERIFICATION'])
        self.assertEqual([s['evidence_id'] for s in d.steps],['fixture_source','',''])
        validate(d,CASE,{'fixture_source':AT})
        with self.assertRaisesRegex(ValueError,'observed policy violation'):
            validate(Decision(CASE['case_id'],'COMPLETE',[],{'has_violation':True}),CASE,{})

    def test_non_deletion_remains_distinct_from_empty_complete(self):
        validate(Decision(CASE['case_id'],'NOT_APPLICABLE',[]),CASE,{})


if __name__=='__main__':unittest.main()

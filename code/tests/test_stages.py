"""Plain Python stage routing: short circuit, bounded replan, validation and failure behavior."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit.engine import AuditEngine
from audit.models import Decision


class StageRoutingTests(unittest.TestCase):
    def engine(self, nondeletion=False, investigate=False):
        engine = object.__new__(AuditEngine)
        engine.config = SimpleNamespace(attribution='relaxed')
        engine.calls = []
        def intent(s):
            engine.calls.append('intent')
            s['diagnostics']={'needs_investigation': investigate}
            if nondeletion:
                s['decision']=Decision('fixture_1','NOT_APPLICABLE',[],s['diagnostics'])
        engine.stage_intent=intent
        for name in ('identity','evidence','state','policy'):
            setattr(engine, 'stage_'+name, lambda s,n=name: engine.calls.append(n))
        def plan(s):
            engine.calls.append('plan')
            s['decision']=Decision('fixture_1','INCOMPLETE',[],s['diagnostics'])
        engine.stage_plan=plan
        engine.stage_plan_reviewer=lambda s: engine.calls.append('plan_reviewer')
        engine.stage_validate=lambda s: engine.calls.append('validate')
        engine.stage_investigator=lambda s: engine.calls.append('investigator')
        return engine

    def test_nondeletion_skips_identity_and_evidence(self):
        engine=self.engine(nondeletion=True)
        self.assertEqual(engine.audit({}).deletion_status,'NOT_APPLICABLE')
        self.assertEqual(engine.calls,['intent','validate'])

    def test_investigation_is_conditional(self):
        for needed in (False,True):
            engine=self.engine(investigate=needed)
            engine.audit({})
            self.assertEqual(engine.calls,['intent','identity','evidence','state','policy','plan','plan_reviewer','validate']+
                             (['investigator'] if needed else []))

    def test_replanned_case_never_reenters_investigator(self):
        engine=self.engine(investigate=True)
        def investigator(s):
            engine.calls.append('investigator')
            s['decision']=engine.audit(s['case'],s['mode'],_investigated=True,intent_override=True)
        engine.stage_investigator=investigator
        engine.audit({})
        self.assertEqual(engine.calls.count('investigator'),1)
        self.assertEqual(engine.calls.count('intent'),2)

    def test_validation_error_propagates_without_investigation_or_retry(self):
        engine=self.engine(investigate=True)
        engine.stage_validate=Mock(side_effect=ValueError('Invalid citation'))
        with self.assertRaisesRegex(ValueError,'Invalid citation'):engine.audit({})
        engine.stage_validate.assert_called_once()
        self.assertNotIn('investigator',engine.calls)


if __name__=='__main__':unittest.main()

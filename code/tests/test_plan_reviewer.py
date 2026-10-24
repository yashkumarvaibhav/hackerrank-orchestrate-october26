"""Reviewer authority, evidence handoff, cache and persistent budget regressions."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import json
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit.config import Config
from audit.engine import AuditEngine
from audit.providers import ProviderClient, BudgetExceeded
from audit.reviewer import validate_flags, review_plan
from test_live import completion, FakeHTTP

AT = '2026-01-01T00:00:00Z'
SPAN = 'account_900001 fictional@example.test present'


def flag(kind='possible_missing_resource', eid='fixture'):
    return {'kind':kind, 'system_id':'account_service', 'resource_id':'account_900001',
            'evidence_ids':[eid], 'reason':'Inspect the profile row.'}


class ReviewerTests(unittest.TestCase):
    def test_unread_future_and_injected_outputs_rejected(self):
        inspected={'fixture':SPAN, 'later':SPAN}
        times={'fixture':AT,'later':'2027-01-01T00:00:00Z'}
        for value in ({'flags':[flag(eid='unread')]}, {'flags':[flag(eid='later')]},
                      {'flags':[flag()],'steps':[]}, {'flags':[{**flag(),'deletion_status':'COMPLETE'}]},
                      {'flags':[{**flag(),'resource_id':'account_900002'}]}, {'flags':[{**flag(),'kind':[]}]}):
            with self.subTest(value=value):
                accepted, rejected = validate_flags(value, inspected, AT, times)
                self.assertFalse(accepted); self.assertTrue(rejected)
        self.assertEqual(validate_flags({'flags':[flag()]},inspected,AT,times),([flag()],[]))

    def test_abstention_is_not_ok(self):
        self.assertEqual(validate_flags({'flags':[]},{},AT,{}),([],[]))
        self.assertFalse(validate_flags({'flags':[{'kind':'ok','system_id':'','resource_id':'','evidence_ids':[], 'reason':'No proof'}]}, {}, AT, {})[0])

    def test_tool_ceiling_and_citation_tracking(self):
        config=Config(reviewer_max_tool_calls=2)
        calls=[]
        def complete(role,messages,schemas,**kw):
            calls.append(kw)
            if kw['tool_choice']=='none': return completion(json.dumps({'flags':[flag()]}))
            return completion(None,[{'id':str(len(calls)),'type':'function',
                'function':{'name':'search_evidence','arguments':'{"query":"account_900001"}'}}])
        client=SimpleNamespace(events=[], complete=complete)
        dispatches=[]
        tools=SimpleNamespace(mode='strict',aliases={'email:fictional@example.test'},
            engine=SimpleNamespace(citation_times={'fixture':AT}),schemas=lambda:[],
            dispatch=lambda *a:dispatches.append(a) or [{'evidence_id':'fixture','excerpt':SPAN}])
        result=review_plan(SimpleNamespace(config=config,client=client,prompt=lambda n:'review'),
            {'case_id':'fixture_case','audit_at':AT},tools,{},[])
        self.assertEqual(len(dispatches),2); self.assertEqual(len(calls),3)
        self.assertEqual(result['handoff'],[flag()]); self.assertEqual(result['inspected_evidence_ids'],['fixture'])
        self.assertTrue(all(c['max_tokens']==600 for c in calls))

    def test_flags_do_not_enter_steps_without_validated_investigator_facts(self):
        from audit.models import Decision
        engine=object.__new__(AuditEngine)
        engine.config=Config(live=True,workflow_attribution=False)
        engine.index=SimpleNamespace(refresh_links=lambda:None)
        engine.inputs={'system_activity':[]}; engine.identity=None; engine.token_owners={}
        case={'case_id':'fixture_case','request_text':'Delete me','audit_at':AT}
        original=Decision('fixture_case','COMPLETE',[],{})
        engine.audit=lambda *a,**kw:Decision('fixture_case','COMPLETE',[],{})
        engine.llm=SimpleNamespace(investigate=lambda *a:{'facts':[], 'tool_calls':1,'status':'finished'})
        diag={'needs_investigation':True,'reviewer_handoff':[flag()], 'plan_review':{'handoff':[flag()]}}
        s={'case':case,'mode':'strict','diagnostics':diag,'aliases':set(),'keys':set(),
           'authorized':True,'investigated':False,'decision':original}
        with patch('audit.engine.WorkflowAttribution'):
            engine.stage_investigator(s)
        self.assertEqual(s['decision'].steps,[]);self.assertEqual(s['decision'].deletion_status,'COMPLETE')
        self.assertEqual(s['decision'].diagnostics['investigation']['accepted_facts'],0)
        self.assertTrue(s['decision'].diagnostics['investigation']['replanned'])

    def test_scoped_cap_persists_and_cached_replay_works_at_cap(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ',{'MISTRAL_API_KEY':'fixture'}):
            cfg=Config(root=Path(tmp),token_cap=10000)
            c=ProviderClient(cfg,opener=FakeHTTP([completion()]))
            messages=[{'role':'user','content':'review'}]
            c.complete('reviewer',messages,max_tokens=10,token_limits=(('reviewer',1000),))
            self.assertEqual(c.budget['scopes']['reviewer'],30)
            resumed=ProviderClient(cfg,opener=FakeHTTP([]))
            # Content cache is independent of cap; hit remains usable at exhaustion.
            resumed.complete('reviewer',messages,max_tokens=10,token_limits=(('reviewer',30),))
            with self.assertRaises(BudgetExceeded):
                resumed.complete('reviewer',[{'role':'user','content':'different'}],max_tokens=10,token_limits=(('reviewer',30),))


if __name__=='__main__':unittest.main()

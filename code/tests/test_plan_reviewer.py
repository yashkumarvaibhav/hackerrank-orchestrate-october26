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
from audit.providers import ProviderClient, ProviderError, GenerationError, BudgetExceeded
from audit.reviewer import validate_flags, review_plan, compact_brief
from test_live import completion, FakeHTTP

AT = '2026-01-01T00:00:00Z'
SPAN = 'account_900001 fictional@example.test present'


def flag(kind='possible_missing_resource', eid='fixture'):
    return {'kind':kind, 'system_id':'account_service', 'resource_id':'account_900001',
            'evidence_ids':[eid], 'reason':'Inspect the profile row.'}


class ReviewerTests(unittest.TestCase):
    def test_provider_outage_preserves_code_decision_and_next_case_finishes(self):
        from audit.live import LiveLLM
        from audit.investigation import degraded_cases
        cases=[{'case_id':'fixture_case_'+str(i),'email':'fictional@example.test','request_text':'Delete me',
                'audit_at':AT,'requested_at':AT,'reported_at':AT} for i in (1,2)]
        inputs={'deletion_requests':cases,'sample_deletion_requests':[], 'user_audit_log':[],
                'system_activity':[],'deletion_rules':[],'evidence_files':[],
                'user_identities':[{'user_id':'user_900001','email':cases[0]['email'],
                                    'phone':'','email_hash':'','updated_at':AT}]}
        llm=object.__new__(LiveLLM)
        llm.config=Config(live=True,workflow_attribution=False)
        llm.intents={};llm.prompt=lambda n:'fixture';llm.prepare_intents=lambda c:None
        llm.classify_intent=lambda t:{'authorized':True,'disagreement':True}
        calls,sleeps=[],[]
        def complete(role,messages,*args,**kwargs):
            calls.append(role)
            if 'fixture_case_1' in json.dumps(messages):
                raise ProviderError(role+': all providers unavailable')
            return completion('{"flags":[]}' if role=='reviewer' else '{"facts":[]}')
        llm.client=SimpleNamespace(events=[],complete=complete,sleep=sleeps.append)
        with patch('audit.engine.load_inputs',return_value=inputs),patch('audit.live.LiveLLM',return_value=llm):
            decisions=AuditEngine(llm.config).run(cases)
        self.assertEqual(len(decisions),2)
        self.assertEqual([(d.deletion_status,d.steps) for d in decisions],[('COMPLETE',[])]*2)
        for stage in ('plan_review','investigation'):
            self.assertEqual(decisions[0].diagnostics[stage]['status'],'unavailable')
            self.assertTrue(decisions[0].diagnostics[stage]['decision_preserved'])
        self.assertEqual(calls[:6],['reviewer']*3+['investigator']*3)
        self.assertEqual(sleeps,[1,2,1,2])
        self.assertNotEqual(decisions[1].diagnostics['plan_review']['status'],'unavailable')
        self.assertEqual(degraded_cases(decisions)[0]['case_id'],'fixture_case_1')
        self.assertEqual(degraded_cases(decisions)[0]['stages'],['reviewer','investigator'])
        # Retry reservations can exhaust a stage cap during an outage. Stop
        # inference immediately, while retaining the same case fallback.
        def exhausted(*args,**kwargs):
            raise BudgetExceeded('fixture stage cap')
        llm.client.complete=exhausted
        tools=SimpleNamespace(mode='strict',aliases=set(),schemas=lambda:[])
        for result in (llm.review_plan(cases[0],tools,{},[]),
                       llm.investigate(cases[0],tools,{'investigation_reasons':['intent_disagreement']})):
            self.assertEqual(result['status'],'unavailable')
            self.assertEqual(result['reason_type'],'budget_exhausted')
        self.assertEqual(sleeps,[1,2,1,2])
        def invalid_generation(*args,**kwargs):
            raise GenerationError('fixture invalid generation across providers')
        llm.client.complete=invalid_generation
        result=llm.investigate(cases[0],tools,{'investigation_reasons':['intent_disagreement']})
        self.assertEqual(result['status'],'unavailable')
        self.assertEqual(result['reason_type'],'provider_failure')

    def test_brief_distinguishes_current_observations_from_future_targets(self):
        steps=[{'step_no':1,'phase':'FINDING','state':'PRESENT','evidence_id':'fixture'},
               {'step_no':2,'phase':'REMEDIATION','state':'ABSENT','evidence_id':''},
               {'step_no':3,'phase':'VERIFICATION','state':'ABSENT','evidence_id':''}]
        brief=compact_brief({'case_id':'fixture_case','audit_at':AT},
                            SimpleNamespace(mode='strict',aliases=set()),{},steps)
        self.assertEqual(brief['draft_steps'][0]['state'],'PRESENT')
        for step in brief['draft_steps'][1:]:
            self.assertNotIn('state',step)
            self.assertEqual(step['target_state'],'ABSENT')
            self.assertEqual(step['timing'],'FUTURE_AFTER_REMEDIATION')
        self.assertEqual(steps[1]['state'],'ABSENT')  # Never mutate serialized plan.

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

    def test_investigator_receives_shared_brief_and_has_three_review_dispatches(self):
        from audit.live import LiveLLM
        llm=object.__new__(LiveLLM);llm.config=Config();llm.intents={};llm.prompt=lambda n:'fixture'
        seen,dispatched=[],[]
        def complete(role,messages,tools,**kw):
            seen.append(json.loads(json.dumps(messages)))
            if kw['tool_choice']=='none': return completion('{"facts":[]}')
            return completion(None,[{'id':str(len(seen)),'type':'function',
                                      'function':{'name':'get_policy','arguments':'{"category":"USER_PROFILE"}'}}])
        llm.client=SimpleNamespace(complete=complete)
        tools=SimpleNamespace(schemas=lambda:[],dispatch=lambda *a:dispatched.append(a) or {'required_action':'DELETE'})
        brief={'identity':{'user_id':'user_900001'},'draft_steps':[],'eligible_observations':[]}
        result=llm._investigate_core({'request_text':'Delete my account'},tools,
            {'investigation_reasons':['plan_review_flag'],'reviewer_handoff':[flag()],'reviewer_handoff_brief':brief})
        self.assertEqual(result['tool_calls'],3);self.assertEqual(len(dispatched),3)
        self.assertEqual(json.loads(seen[0][2]['content'])['brief'],brief)

    def test_invalid_tool_generation_gets_one_final_format_recovery(self):
        from audit.live import LiveLLM
        llm=object.__new__(LiveLLM);llm.config=Config();llm.intents={};llm.prompt=lambda n:'fixture'
        calls=[]
        def complete(role,messages,tools,**kw):
            calls.append(tools)
            if len(calls)==1:
                return completion(None,[{'id':'read','type':'function','function':{'name':'get_policy','arguments':'{}'}}])
            if len(calls)==2:raise GenerationError('fixture invalid tool output')
            return completion('{"facts":[],"notes":"Flag unsupported after policy read."}')
        llm.client=SimpleNamespace(complete=complete)
        tools=SimpleNamespace(schemas=lambda:[{'fixture':True}],dispatch=lambda *a:{'required_action':'DELETE'})
        r=llm._investigate_core({'request_text':'Delete my account'},tools,{'investigation_reasons':['plan_review_flag']})
        self.assertEqual(r['tool_calls'],1);self.assertEqual(r['facts'],[])
        self.assertEqual(len(calls),3);self.assertIsNone(calls[-1])

    def test_flags_do_not_enter_steps_without_validated_investigator_facts(self):
        from audit.models import Decision
        engine=object.__new__(AuditEngine)
        engine.config=Config(live=True,workflow_attribution=False)
        engine.index=SimpleNamespace(refresh_links=lambda:None)
        engine.inputs={'system_activity':[]}; engine.identity=None; engine.token_owners={}
        case={'case_id':'fixture_case','request_text':'Delete me','audit_at':AT}
        original=Decision('fixture_case','COMPLETE',[],{})
        engine.audit=lambda *a,**kw:Decision('fixture_case','COMPLETE',[],{})
        engine.llm=SimpleNamespace(investigate=lambda *a:{'facts':[], 'tool_calls':1,'status':'finished',
            'intent':{'authorized':False,'quote':'Delete'}})
        diag={'needs_investigation':True,'investigation_reasons':['plan_review_flag'],
              'reviewer_handoff':[flag()], 'plan_review':{'handoff':[flag()]}}
        s={'case':case,'mode':'strict','diagnostics':diag,'aliases':set(),'keys':set(),
           'authorized':True,'investigated':False,'decision':original}
        with patch('audit.engine.WorkflowAttribution'):
            engine.stage_investigator(s)
        self.assertEqual(s['decision'].steps,[]);self.assertEqual(s['decision'].deletion_status,'COMPLETE')
        self.assertEqual(s['decision'].diagnostics['investigation']['accepted_facts'],0)
        self.assertFalse(s['decision'].diagnostics['investigation']['intent_accepted'])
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

    def test_newly_resolved_authorization_gets_one_review_handoff(self):
        case={'case_id':'fixture_case','email':'fictional@example.test','request_text':'Unclear request',
              'audit_at':AT,'requested_at':AT,'reported_at':AT}
        inputs={'deletion_requests':[case],'sample_deletion_requests':[], 'user_audit_log':[],
                'system_activity':[],'deletion_rules':[],'evidence_files':[],
                'user_identities':[{'user_id':'user_900001','email':case['email'],
                                    'phone':'','email_hash':'','updated_at':AT}]}
        reviews,investigations=[],[]
        def investigate(*args):
            investigations.append(args[2])
            return {'facts':[], 'status':'finished' if len(investigations)==1 else 'unavailable',
                    'reason':'fixture provider outage', 'tool_calls':1,
                    'intent':{'authorized':True,'quote':'request'} if len(investigations)==1 else None}
        def review(*args):
            reviews.append(args)
            return {'flags':[flag()],'handoff':[flag()],'status':'finished'}
        fake=SimpleNamespace(prepare_intents=lambda c:None,
            classify_intent=lambda t:{'authorized':None,'disagreement':True},
            investigate=investigate,review_plan=review)
        with patch('audit.engine.load_inputs',return_value=inputs),patch('audit.live.LiveLLM',return_value=fake):
            decision=AuditEngine(Config(live=True,workflow_attribution=False)).audit(case)
        self.assertEqual(len(reviews),1); self.assertEqual(len(investigations),2)
        self.assertTrue(investigations[1]['reviewer_handoff'])
        self.assertEqual(decision.deletion_status,'COMPLETE'); self.assertEqual(decision.steps,[])
        self.assertEqual(len(decision.diagnostics['investigation_history']),2)
        from audit.investigation import degraded_cases
        self.assertEqual(degraded_cases([decision])[0]['stages'],['investigator'])

    def test_intent_and_review_handoffs_share_six_dispatches(self):
        case={'case_id':'fixture_case','email':'fictional@example.test','request_text':'Unclear request',
              'audit_at':AT,'requested_at':AT,'reported_at':AT}
        inputs={'deletion_requests':[case],'sample_deletion_requests':[], 'user_audit_log':[],
                'system_activity':[],'deletion_rules':[],'evidence_files':[],
                'user_identities':[{'user_id':'user_900001','email':case['email'],'phone':'','email_hash':'','updated_at':AT}]}
        budgets=[]
        def investigate(case,tools,diag):
            budgets.append(tools.dispatch_budget)
            return {'facts':[],'status':'finished','tool_calls':5 if len(budgets)==1 else tools.dispatch_budget,
                    'intent':{'authorized':True,'quote':'request'} if len(budgets)==1 else None}
        fake=SimpleNamespace(prepare_intents=lambda c:None,
            classify_intent=lambda t:{'authorized':None,'disagreement':True},investigate=investigate,
            review_plan=lambda *a:{'flags':[flag()],'handoff':[flag()],'status':'finished'})
        with patch('audit.engine.load_inputs',return_value=inputs),patch('audit.live.LiveLLM',return_value=fake):
            d=AuditEngine(Config(live=True,workflow_attribution=False)).audit(case)
        self.assertEqual(budgets,[6,1])
        self.assertEqual(sum(i['tool_calls'] for i in d.diagnostics['investigation_history']),6)
        self.assertNotIn('intent_disagreement',d.diagnostics['uncertainty'])


if __name__=='__main__':unittest.main()

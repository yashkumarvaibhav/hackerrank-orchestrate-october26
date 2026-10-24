"""Regressions for the ordered correctness review; no sample labels in predictions."""
import hashlib
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit.models import Observation
from audit.state import infer_state
from audit.policy import Policy
from audit.planner import plan

ROOT=Path(__file__).resolve().parents[2]
AT='2026-05-01T00:00:00Z'


class ReviewRegressions(unittest.TestCase):
    def test_01_organizer_files_remain_original(self):
        if not (ROOT/'AGENTS.md').exists():self.skipTest('source archive does not bundle organizer files')
        self.assertEqual(hashlib.sha256((ROOT/'AGENTS.md').read_bytes()).hexdigest(),AGENTS_SHA)
        self.assertEqual(hashlib.sha256((ROOT/'problem_statement.md').read_bytes()).hexdigest(),PROBLEM_SHA)
        digest=hashlib.sha256()
        for p in sorted((ROOT/'dataset').rglob('*')):
            if p.is_file():digest.update(p.relative_to(ROOT).as_posix().encode()+b'\0'+p.read_bytes()+b'\0')
        self.assertEqual(digest.hexdigest(),DATASET_SHA)

    def test_02_summary_markers_cannot_hide_surviving_identifiers(self):
        for category in ('ANALYTICS_PROFILE','PRODUCT_TELEMETRY'):
            for field in ('user_id','customer_reference','subject_reference','name','email','linked_user_id'):
                with self.subTest(category=category,field=field):
                    self.assertEqual(infer_state(category,{'direct_identifiers':0,field:'user_990001'}),'PRESENT')
            self.assertEqual(infer_state(category,{'direct_identifiers':0,'result':'ANONYMIZED','user_id':'user_990001'}),'PRESENT')
        self.assertEqual(infer_state('ANALYTICS_PROFILE',{'direct_identifiers':0,'profile':{'user_id':'user_990001'}}),'PRESENT')
        self.assertEqual(infer_state('SUPPORT_MESSAGE',{'message_text':'[REDACTED]','contact':{'email':'fictional@example.test'}}),'PRESENT')
        self.assertEqual(infer_state('ANALYTICS_PROFILE',{'result':'ANONYMIZED','subject_reference':'no direct identifier'}),'ANONYMIZED')
        self.assertEqual(infer_state('SUPPORT_MESSAGE',{'email':'[REDACTED]','message_text':'[REDACTED]'}),'REDACTED')
        for category in ('SUPPORT_MESSAGE','EMAIL_DELIVERY_LOG','ACCOUNT_TOMBSTONE'):
            for field in ('email','requester_email','recipient_email','phone','display_name'):
                self.assertEqual(infer_state(category,{'message_text':'[REDACTED]',field:'fictional@example.test'}),'PRESENT')
        self.assertEqual(infer_state('ACCOUNT_TOMBSTONE',{'user_id':'user_990001','name':None,'email':None,'phone':None,'email_hash':None}),'REDACTED')

    def test_03_retention_and_legal_hold_are_evaluated_at_audit_cutoff(self):
        policy=Policy([{'data_category':'SECURITY_AUDIT_LOG','required_action':'RETAIN'},
                       {'data_category':'LEGAL_HOLD_RECORD','required_action':'RETAIN'}])
        def obs(cat,data):return Observation('security_service','audit_record_990001',cat,'PRESENT','fixture',AT,AT,'fixture',data=data)
        retained=obs('SECURITY_AUDIT_LOG',{'retention_until':'2026-06-01T00:00:00Z'})
        self.assertEqual(policy.assess(retained,AT)[3],'VERIFY_RECORD_PRESENT')
        self.assertEqual(policy.assess(retained,'2026-07-01T00:00:00Z')[2],'DELETE_RECORD')
        for value in (False,'false',0,'0'):
            self.assertEqual(policy.assess(obs('LEGAL_HOLD_RECORD',{'legal_hold_active':value}),AT)[2],'DELETE_RECORD')
        self.assertEqual(policy.assess(obs('LEGAL_HOLD_RECORD',{'legal_hold_active':True}),AT)[3],'VERIFY_RECORD_PRESENT')
        self.assertIsNone(policy.assess(obs('SECURITY_AUDIT_LOG',{}),AT)[0])

    def test_04_unknown_replica_cannot_remove_remediation_verification(self):
        a=Observation('account_service','account_990001','USER_PROFILE','PRESENT','fixture',AT,AT,'fixture')
        unknown=replace(a,state='UNKNOWN',copy='replica')
        d=plan({'case_id':'fixture_990001','audit_at':AT},[a,unknown],Policy([{'data_category':'USER_PROFILE','required_action':'DELETE'}]),{'uncertainty':[]})
        self.assertEqual([s['operation'] for s in d.steps],['REPORT_REMAINING_RECORD','DELETE_RECORD','VERIFY_RECORD_ABSENT'])
        self.assertEqual(d.steps[-1]['evidence_id'],'')
        self.assertIn('policy_or_state_unknown:account_service/account_990001',d.diagnostics['uncertainty'])

AGENTS_SHA='290b327083d21bc0a37d820a417bc2060e2f0c2127104868aa4b9451b5a92910'
PROBLEM_SHA='dd478250158b4fe387159ea924493e2dda0404edbbb585c92d9f9bb25237156b'
DATASET_SHA='6f08e8795f18e852c409ccaa8b87932fe2e1a4638112f82e3a15e152c8db9195'

class MoreReviewRegressions(unittest.TestCase):
    def test_05_png_catalog_membership_cannot_link_an_unseen_pair(self):
        from audit.identity import IdentityIndex
        from audit.semantic import validated_fact
        identity=IdentityIndex([{'user_id':'user_990001','email':'fictional@example.test','phone':'','email_hash':'','updated_at':AT}],[])
        fact={'kind':'observation','category':'USER_PROFILE','resource_id':'account_990001','state':'PRESENT',
              'identifiers':['fictional@example.test'],'visible_text_span':'account_990001 fictional@example.test present'}
        row={'captured_at':AT,'file_path':'evidence/images/fixture.png'}
        for ocr in ('unrelated screen','account_990001 other@example.test','account_990002 fictional@example.test',
                    'account_990001 other@example.test\n\naccount_990002 fictional@example.test'):
            self.assertIsNone(validated_fact(fact,ocr,row,identity,known_resources={'account_990001'})[0])
        self.assertIsNotNone(validated_fact(fact,'account_99000l fictlonal@example.test present',row,identity,known_resources=set())[0])
        filtered={**fact,'identifiers':['user_990001'],'visible_text_span':'account_990001 user_990001 present'}
        screen='Subject filter user_990001\n\n'+('header\n'*20)+'account_990001'
        self.assertIsNotNone(validated_fact(filtered,screen,row,identity,known_resources=set())[0])
        self.assertIsNone(validated_fact(filtered,'account_990001 user_990002',row,identity,known_resources=set())[0])
        audit={**filtered,'category':'SECURITY_AUDIT_LOG','resource_id':'audit_record_990001',
               'visible_text_span':'audit_record_990001 user_990001 security event present'}
        self.assertIsNotNone(validated_fact(audit,'audlt_secord_990001 user_990001',row,identity,known_resources={'audit_record_990001','audit_record_990002'})[0])
        self.assertIsNone(validated_fact(audit,'audlt_record_99000l user_990001',row,identity,known_resources={'audit_record_990001','audit_record_990002'})[0])

    def test_06_unresolved_authorization_rechecks_once_and_cannot_complete(self):
        from unittest.mock import patch
        from audit.engine import AuditEngine
        from audit.config import Config
        case={'case_id':'fixture_990001','email':'fictional@example.test','request_text':'Unclear request',
              'audit_at':AT,'requested_at':AT,'reported_at':AT}
        inputs={'deletion_requests':[case],'sample_deletion_requests':[], 'user_audit_log':[],'system_activity':[],
                'user_identities':[{'user_id':'user_990001','email':case['email'],'phone':'','email_hash':'','updated_at':AT}],
                'deletion_rules':[],'evidence_files':[]}
        for override in (None,True):
            calls=[]
            def investigate(*args):
                calls.append(1)
                return {'facts':[],'intent':None if override is None else {'authorized':True,'quote':'request'}}
            fake=SimpleNamespace(prepare_intents=lambda c:None,classify_intent=lambda t:{'authorized':None,'disagreement':True},investigate=investigate)
            with patch('audit.engine.load_inputs',return_value=inputs),patch('audit.live.LiveLLM',return_value=fake):
                fake.review_plan=lambda *args: {'flags':[], 'handoff':[], 'status':'abstained'}
                d=AuditEngine(Config(live=True,workflow_attribution=False)).audit(case)
            self.assertEqual(len(calls),1)
            self.assertEqual(d.deletion_status,'INCOMPLETE' if override is None else 'COMPLETE')
            if override is None:self.assertTrue(d.diagnostics['authorization_unresolved'])

    def test_07_target_errors_fall_back_but_shared_request_bug_stops(self):
        import io,json,os,tempfile,urllib.error
        from unittest.mock import patch
        from audit.config import Config
        from audit.providers import ProviderClient,ProviderError
        payload={'choices':[{'message':{'role':'assistant','content':'{}'}}],'usage':{'prompt_tokens':1,'completion_tokens':1}}
        for status,error,stop in [(401,{},False),(403,{},False),(404,{},False),
                                  (400,{'code':'model_not_found','param':'model'},False),
                                  (400,{'code':'invalid_request_error','param':'messages'},True)]:
            with self.subTest(status=status,error=error),tempfile.TemporaryDirectory() as tmp:
                attempts=[]
                def opener(req,**kwargs):
                    attempts.append(req)
                    if len(attempts)==1:raise urllib.error.HTTPError('https://example.test',status,'redacted',{},io.BytesIO(json.dumps({'error':error}).encode()))
                    return io.BytesIO(json.dumps(payload).encode())
                client=ProviderClient(Config(cache_dir=Path(tmp)),opener=opener)
                with patch.dict(os.environ,{'MISTRAL_API_KEY':'fixture','GROQ_API_KEY':'fixture'}):
                    if stop:
                        with self.assertRaises(ProviderError):client.complete('intent',[{'role':'user','content':'delete'}])
                    else:client.complete('intent',[{'role':'user','content':'delete'}])
                self.assertEqual(len(attempts),1 if stop else 2)

    def test_08_gap_routing_alias_bounds_and_hard_token_cap(self):
        import json,tempfile
        from audit.config import Config
        from audit.alias_search import alias_search
        from audit.providers import ProviderClient,BudgetExceeded
        from audit.investigation import investigation_reasons
        reasons=investigation_reasons({'uncertainty':['account_resource_unattributed','state_unavailable:account_service/account_990001']})
        self.assertEqual(reasons,['missing_account_attribution','unavailable_state'])
        for cap in (0,6000):
            with tempfile.TemporaryDirectory() as tmp:
                config=Config(cache_dir=Path(tmp),alias_token_cap=cap)
                client=ProviderClient(config)
                calls=[];queries=[]
                def complete(*args,**kwargs):
                    calls.append(client.config)
                    # Simulate fallback reservations repeatedly until the independent
                    # hard ceiling stops us, including unknown failed-call usage.
                    for _ in range(20):client.reserve(1000)
                    raise AssertionError('cap did not stop repeated reservations')
                client.complete=complete
                def dispatch(name,args):
                    queries.append(args)
                    return [{'evidence_id':'fixture','captured_at':AT,'use':'inspect_internal_timestamp_before_state_use',
                             'excerpt':'account_990001 fictional@example.test PRESENT'}]
                tools=SimpleNamespace(aliases={'email:fictional@example.test','user:user_990001','email:old@example.test','hash:'+'a'*64},
                                      keys=set(),case={'audit_at':AT},dispatch=dispatch)
                if cap==0:
                    original_complete=ProviderClient.complete.__get__(client,ProviderClient)
                    def cache_only(*args,**kwargs):
                        self.assertTrue(client.config.cache_only)
                        return original_complete(*args,**kwargs)
                    client.complete=cache_only
                result=alias_search(tools,{'uncertainty':['account_resource_unattributed']},client,config,tool_budget=2)
                self.assertLessEqual(len(queries),2)
                self.assertLessEqual(result['budget_tokens'],cap)
                if cap:self.assertTrue(calls)
                charged=json.loads((client.run_dir/'alias_search_budget.json').read_text())['charged']
                self.assertLessEqual(charged,cap)
                self.assertIs(client.config,config)

    def test_07_malformed_target_response_falls_back(self):
        import io,json,os,tempfile
        from unittest.mock import patch
        from audit.config import Config
        from audit.providers import ProviderClient
        payload={'choices':[{'message':{'role':'assistant','content':'{}'}}],'usage':{'prompt_tokens':1,'completion_tokens':1}}
        for bad in (b'not JSON',b'{"usage":{}}'):
            with tempfile.TemporaryDirectory() as tmp:
                attempts=[]
                def opener(*args,**kwargs):
                    attempts.append(1)
                    return io.BytesIO(bad if len(attempts)==1 else json.dumps(payload).encode())
                client=ProviderClient(Config(cache_dir=Path(tmp)),opener=opener)
                with patch.dict(os.environ,{'MISTRAL_API_KEY':'fixture','GROQ_API_KEY':'fixture'}):
                    client.complete('intent',[{'role':'user','content':'delete'}])
                self.assertEqual(len(attempts),2)

    def test_operational_name_fields_are_not_personal_names(self):
        metadata={k:'customer_activity' for k in ('event_name','index_name','connector_name','file_name','collection_name')}
        for category in ('ANALYTICS_PROFILE','PRODUCT_TELEMETRY'):
            self.assertEqual(infer_state(category,{'direct_identifiers':0,**metadata}),'ANONYMIZED')
            self.assertEqual(infer_state(category,{'direct_identifiers':0,**metadata,'customer_name':'Fictional Person'}),'PRESENT')
        self.assertEqual(infer_state('SUPPORT_MESSAGE',{'message_text':'[REDACTED]',**metadata}),'REDACTED')
        self.assertEqual(infer_state('SUPPORT_MESSAGE',{'message_text':'[REDACTED]',**metadata,'requester_name':'Fictional Person'}),'PRESENT')

    def test_phone_pair_uses_typed_normalized_token(self):
        from audit.identity import IdentityIndex
        from audit.semantic import validated_fact
        identity=IdentityIndex([{'user_id':'user_990001','email':'fictional@example.test','phone':'+12025550199','email_hash':'','updated_at':AT}],[])
        fact={'kind':'observation','resource_id':'account_990001','category':'USER_PROFILE','state':'PRESENT',
              'identifiers':['user_990001','fictional@example.test','+12025550199'],
              'visible_text_span':'user_990001 account_990001 fictional@example.test Phone +1 202 555 0199'}
        text='Customer\nuser_990001 - account_990001\nEmail Phone\nfictional@example.test +1 202 555 0199'
        valid,reason=validated_fact(fact,text,{'file_path':'evidence/images/fixture.png','captured_at':AT},identity,known_resources=set())
        self.assertIsNotNone(valid,reason)
        self.assertIn('phone:12025550199',valid['subjects'])

    def test_secondary_ocr_recovers_exact_filtered_record_without_catalog(self):
        import tempfile
        from collections import defaultdict
        from unittest.mock import patch
        from audit.identity import IdentityIndex
        from audit.config import Config
        from audit.evidence_index import EvidenceIndex
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/'dataset/evidence/images/fixture.png';p.parent.mkdir(parents=True);p.write_bytes(b'fixture')
            index=object.__new__(EvidenceIndex);index.config=Config(root=root)
            index.identity=IdentityIndex([{'user_id':'user_990001','email':'fictional@example.test','phone':'','email_hash':'','updated_at':AT}],[])
            index.known_resources=set();index.by_resource=defaultdict(list);index.links=[];index.edges=[]
            row={'file_id':'fixture_image','file_path':'evidence/images/fixture.png','captured_at':AT}
            fact={'kind':'observation','resource_id':'audit_record_990001','category':'SECURITY_AUDIT_LOG','state':'PRESENT',
                  'identifiers':['user_990001'],'visible_text_span':'audit_record_990001 user_990001 security event'}
            alternate='Subject filter: user_990001\nSecurity events\naudit_record_990001 user_990001'
            with patch('audit.evidence_index.subprocess.run',return_value=SimpleNamespace(stdout=alternate)) as run:
                for _ in range(2):
                    ok,reason=index.ingest_candidate(fact,row,'Subject filter user_990001\naudlt_secord_990001','page:1')
                    self.assertTrue(ok,reason)
                run.assert_called_once()
                self.assertEqual(run.call_args.args[0][-2:],['--psm','6'])
            obs=index.by_resource['security_service','audit_record_990001'][0]
            self.assertEqual(obs.evidence_id,'fixture_image')
            self.assertEqual(obs.data['grounding']['ocr_mode'],'psm6')

    def test_execution_counts_distinguish_model_calls_from_alias_only_search(self):
        from audit.investigation import execution_counts
        from audit.models import Decision
        decisions=[Decision('fixture_1','COMPLETE',[],{'investigation':{
            'status':'alias_only','execution':{'llm_investigator_ran':False,'all_model_responses':0,'http_attempts':0},
            'alias_search':{'tool_calls':3,'model_response_used':False}}}),
            Decision('fixture_2','COMPLETE',[],{'investigation':{
            'status':'finished','execution':{'llm_investigator_ran':True,'core_model_responses':2,'all_model_responses':3,'http_attempts':0},
            'alias_search':{'tool_calls':1,'model_response_used':True,'model_responses':1}}}),
            Decision('fixture_3','COMPLETE',[],{'needs_investigation':True,'investigation':{'status':'not_needed'}})]
        counts=execution_counts(decisions)
        self.assertEqual(counts['routed_cases'],2)
        self.assertEqual(counts['llm_investigator_cases'],1)
        self.assertEqual(counts['alias_search_cases'],2)
        self.assertEqual(counts['alias_interpretation_cases'],1)
        self.assertEqual(counts['any_llm_investigation_cases'],1)
        self.assertEqual(counts['new_http_cases'],0)
        self.assertEqual(counts['alias_tool_dispatches'],4)

"""Live boundary tests use mock HTTP only; no credentials or network are required."""
from pathlib import Path
from types import SimpleNamespace
from dataclasses import replace
from unittest.mock import patch
from collections import defaultdict
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit.config import Config
from audit.providers import ProviderClient, ProviderError, BudgetExceeded, load_dotenv
from audit.live import LiveLLM
from audit.semantic import validated_fact, artifact_context
from audit.identity import IdentityIndex
from audit.evidence_index import EvidenceIndex

AT = '2026-01-01T00:00:00Z'


def completion(content='{}', calls=None):
    msg = {'role':'assistant','content':content}
    if calls:
        msg['tool_calls'] = calls
    return {'choices':[{'message':msg,'finish_reason':'tool_calls' if calls else 'stop'}],
            'usage':{'prompt_tokens':20,'completion_tokens':10}}


class FakeHTTP:
    def __init__(self, responses):
        self.responses = list(responses); self.bodies = []
    def __call__(self, request, **kw):
        self.bodies.append(json.loads(request.data))
        result = self.responses.pop(0)
        if isinstance(result,Exception):
            raise result
        return io.BytesIO(json.dumps(result).encode())


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name)
        self.settings = self.root/'settings.json'; self.settings.write_text(json.dumps({'retries':0}))
        self.config = Config(root=self.root,cache_dir=self.root/'cache',live=True,llm_config=self.settings,run_id='test')
        self.env = patch.dict(os.environ,{'GROQ_API_KEY':'secret-test','MISTRAL_API_KEY':'secret-test','CEREBRAS_API_KEY':'secret-test','GEMINI_API_KEY':'secret-test'})
        self.env.start()
    def tearDown(self):
        self.env.stop(); self.tmp.cleanup()
    def test_cache_and_usage_resume(self):
        http = FakeHTTP([completion()]); c = ProviderClient(self.config,opener=http)
        first = c.complete('intent',[{'role':'user','content':'delete'}])
        self.assertEqual(first,c.complete('intent',[{'role':'user','content':'delete'}]))
        resumed = ProviderClient(self.config,opener=FakeHTTP([]))
        self.assertEqual(resumed.stats['live_calls'],1)
        self.assertEqual(resumed.stats['input_tokens'],20)
        self.assertEqual(resumed.stats['cache_hits'],1)
        self.assertEqual(resumed.budget['charged'],30)
        self.assertNotIn('secret-test',c.ledger.read_text())
    def test_prompt_input_role_and_model_cache_separation(self):
        http = FakeHTTP([completion()]*4); c = ProviderClient(self.config,opener=http)
        c.complete('intent',[{'role':'user','content':'a'}]); c.complete('intent',[{'role':'user','content':'b'}])
        c.complete('comparison',[{'role':'user','content':'a'}])
        c.roles['intent'] = ['mistral:other-model']; c.complete('intent',[{'role':'user','content':'a'}])
        self.assertEqual(c.stats['live_calls'],4)
        self.assertEqual(len(list((self.config.cache_dir/'live').glob('*.json'))),4)
    def test_429_and_503_fallback(self):
        for code in [429,503]:
            with self.subTest(code=code):
                config = replace(self.config,run_id='test'+str(code),cache_dir=self.root/('cache'+str(code)))
                http = FakeHTTP([urllib.error.HTTPError('https://example.test',code,'redacted',{},None),completion()])
                c = ProviderClient(config,opener=http)
                c.complete('intent',[{'role':'user','content':str(code)}])
                self.assertEqual(http.bodies[-1]['model'],'openai/gpt-oss-20b')
                self.assertEqual(c.stats['live_calls'],2)
                self.assertEqual(c.stats['unknown_usage_calls'],1)
    def test_fallback_cache_prevents_new_primary_call_after_resume(self):
        http=FakeHTTP([urllib.error.HTTPError('https://example.test',503,'redacted',{},None),completion()])
        c=ProviderClient(self.config,opener=http)
        c.complete('intent',[{'role':'user','content':'fallback cache'}])
        resumed=ProviderClient(self.config,opener=FakeHTTP([]));resumed.cooldowns={}
        resumed.complete('intent',[{'role':'user','content':'fallback cache'}])
        self.assertEqual(resumed.stats['live_calls'],2)
        self.assertEqual(resumed.stats['cache_hits'],1)
    def test_interrupted_start_is_counted_without_double_counting_finished_call(self):
        c=ProviderClient(self.config,opener=FakeHTTP([completion()]))
        c.complete('intent',[{'role':'user','content':'completed'}])
        c.event(provider='groq',model='fixture',role='intent',status='started',attempt_id='interrupted',
            cache_hit=False,input_tokens=None,output_tokens=None,paid_equivalent_usd=0)
        self.assertEqual(c.stats['live_calls'],2)
        self.assertEqual(c.stats['unknown_usage_calls'],1)
    def test_retry_backoff(self):
        self.settings.write_text(json.dumps({'retries':1}))
        http = FakeHTTP([urllib.error.HTTPError('https://example.test',500,'redacted',{'Retry-After':'3'},None),completion()])
        sleeps=[]; c=ProviderClient(self.config,opener=http,sleep=sleeps.append)
        c.complete('intent',[{'role':'user','content':'retry'}])
        self.assertEqual(sleeps,[3])
        self.assertEqual(len(http.bodies),2)
    def test_nonretryable_error_does_not_leak_body_or_fallback(self):
        http = FakeHTTP([urllib.error.HTTPError('https://example.test',401,'secret-test',{},None)])
        c=ProviderClient(self.config,opener=http)
        with self.assertRaises(ProviderError) as error:
            c.complete('intent',[{'role':'user','content':'delete'}])
        self.assertNotIn('secret-test',str(error.exception)); self.assertNotIn('secret-test',c.ledger.read_text())
        self.assertEqual(len(http.bodies),1)
    def test_budget_and_cache_only_never_call_network(self):
        http=FakeHTTP([]); c=ProviderClient(replace(self.config,token_cap=1),opener=http)
        with self.assertRaises(BudgetExceeded): c.complete('intent',[{'role':'user','content':'a'}])
        c=ProviderClient(replace(self.config,cache_only=True),opener=http)
        with self.assertRaises(ProviderError): c.complete('intent',[{'role':'user','content':'a'}])
        self.assertFalse(http.bodies)
    def test_groq_tool_context_is_bounded_without_losing_call_ids(self):
        http=FakeHTTP([completion()]);c=ProviderClient(self.config,opener=http)
        c.roles['investigator']=['groq:openai/gpt-oss-120b']
        messages=[{'role':'user','content':'Inspect'},
            {'role':'assistant','content':None,'tool_calls':[{'id':'call-1','type':'function','function':{'name':'resolve_identity','arguments':'{}'}}]},
            {'role':'tool','tool_call_id':'call-1','content':'x'*20000}]
        tools=[{'type':'function','function':{'name':'resolve_identity','parameters':{'type':'object','properties':{}}}}]
        c.complete('investigator',messages,tools)
        sent=http.bodies[0]['messages']
        self.assertEqual(sent[-1]['tool_call_id'],'call-1')
        self.assertLessEqual(c.estimate(sent,tools)+1600,8000)
        self.assertEqual(len(messages[-1]['content']),20000)
    def test_completed_tpm_uses_measured_usage(self):
        c=ProviderClient(self.config,opener=FakeHTTP([completion()]))
        c.complete('intent',[{'role':'user','content':'token measurement'}])
        self.assertEqual(c.windows['mistral'][-1][1],30)
    def test_rate_window_limits_groq_across_resumes(self):
        clock=[100.0]; sleeps=[]
        def sleep(n): sleeps.append(n); clock[0]+=n
        c=ProviderClient(self.config,opener=FakeHTTP([]),now=lambda:clock[0],sleep=sleep)
        c.throttle('groq',7000)
        d=ProviderClient(self.config,opener=FakeHTTP([]),now=lambda:clock[0],sleep=sleep)
        d.throttle('groq',2000)
        self.assertGreaterEqual(sum(sleeps),61)
    def test_dotenv_literal_no_override_or_shell_execution(self):
        p=self.root/'.env'; p.write_text('GROQ_API_KEY=override\nexport NEW_TEST_KEY="$(do_not_execute)"\nBAD LINE\n# secret\n')
        try:
            load_dotenv(p)
            self.assertEqual(os.environ['GROQ_API_KEY'],'secret-test')
            self.assertEqual(os.environ['NEW_TEST_KEY'],'$(do_not_execute)')
        finally: os.environ.pop('NEW_TEST_KEY',None)
    def test_paid_report_from_ledger(self):
        c=ProviderClient(self.config,opener=FakeHTTP([completion()]))
        c.complete('intent',[{'role':'user','content':'report'}])
        c.write_report(self.root/'usage.md')
        self.assertIn('input 20, output 10',(self.root/'usage.md').read_text())
        self.assertAlmostEqual(c.stats['estimated_cost_usd'],0.000006)


class SemanticTests(unittest.TestCase):
    def setUp(self):
        self.identity=IdentityIndex([{'user_id':'user_900001','email':'fictional@example.test','phone':'+1 202 555 0199','email_hash':'a'*64,'updated_at':AT},
            {'user_id':'user_900002','email':'other@example.test','phone':'+1 202 555 0188','email_hash':'b'*64,'updated_at':AT}],[])
        self.row={'file_id':'fixture_1','captured_at':AT}
        self.text='Support attachment support_900001 for fictional@example.test is available.'
        self.fact={'kind':'observation','resource_id':'support_900001','category':'SUPPORT_ATTACHMENT','state':'PRESENT',
            'identifiers':['fictional@example.test'],'visible_text_span':self.text,'observed_at':'','date_span':''}
    def test_grounded_fact_enters_index_with_file_citation(self):
        index=object.__new__(EvidenceIndex); index.identity=self.identity
        index.links=[];index.edges=[];index.by_resource=defaultdict(list)
        ok,reason=index.ingest_candidate(self.fact,self.row,self.text,'page:1')
        self.assertTrue(ok,reason)
        obs=index.by_resource['support_platform','support_900001'][0]
        self.assertEqual(obs.evidence_id,'fixture_1');self.assertEqual(obs.state,'PRESENT')
        self.assertFalse(obs.eligible('2025-12-31T00:00:00Z'))
    def test_invented_quote_resource_identity_category_and_date_rejected(self):
        mutations=[{'visible_text_span':'hallucinated text'}, {'resource_id':'support_900099'},
            {'identifiers':['invented@example.test']},{'category':'SECURITY_AUDIT_LOG'},
            {'observed_at':'2025-01-01T00:00:00Z','date_span':'2025-01-01T00:00:00Z'},
            {'state':'REDACTED'}]
        for change in mutations:
            with self.subTest(change=change):
                valid,reason=validated_fact({**self.fact,**change},self.text,self.row,self.identity)
                self.assertIsNone(valid,reason)
    def test_multiple_customers_cannot_be_merged(self):
        text=self.text+' Other customer other@example.test'
        fact={**self.fact,'visible_text_span':text}
        valid,reason=validated_fact(fact,text,self.row,self.identity)
        self.assertIsNone(valid);self.assertEqual(reason,'multiple_subjects_in_span')
    def test_future_state_rejected_even_with_relaxed_ownership(self):
        valid,reason=validated_fact(self.fact,self.text,self.row,self.identity,'2025-12-31T00:00:00Z',ownership_mode='relaxed')
        self.assertIsNone(valid);self.assertEqual(reason,'future_state')
        valid,reason=validated_fact({**self.fact,'kind':'ownership'},self.text,self.row,self.identity,
            '2025-12-31T00:00:00Z',ownership_mode='relaxed')
        self.assertIsNotNone(valid)
    def test_attachment_properties_type_spans_same_document_pages(self):
        fact={**self.fact,'category':'SUPPORT_MESSAGE'}
        context='support_900001 delivery correction\nAttachment properties and upload history\nuploader customer'
        self.assertEqual(artifact_context(fact,context)['category'],'SUPPORT_ATTACHMENT')
        self.assertEqual(artifact_context(fact,'support_900001 shared support conversation')['category'],'SUPPORT_MESSAGE')
        self.assertEqual(artifact_context(fact,context+' support_900002')['category'],'SUPPORT_MESSAGE')
    def test_source_date_is_parsed_independently_from_pdf_table_cells(self):
        text='Security journal audit_record_900001 subject user_900001 retain until 25 Aug 2027 04 03 UTC'
        fact={**self.fact,'resource_id':'audit_record_900001','category':'SECURITY_AUDIT_LOG',
            'identifiers':['user_900001'],'visible_text_span':text,
            'retention_until':'2027-08-25T04:03:00Z','retention_span':'2027-08-25T04:03:00Z'}
        valid,reason=validated_fact(fact,text,self.row,self.identity)
        self.assertIsNotNone(valid,reason)
        fact['retention_until']='2028-08-25T04:03:00Z'
        self.assertIsNone(validated_fact(fact,text,self.row,self.identity)[0])
    def test_ocr_column_label_order_does_not_invalidate_exact_values(self):
        text='account_900001 Email Phone fictional@example.test +1 202 555 0199'
        fact={**self.fact,'resource_id':'account_900001','category':'USER_PROFILE',
            'identifiers':['fictional@example.test','+12025550199'],
            'visible_text_span':'account_900001 Email fictional@example.test Phone +1 202 555 0199'}
        valid,reason=validated_fact(fact,text,self.row,self.identity)
        self.assertIsNotNone(valid,reason)
    def test_negative_process_state_not_accepted_as_active(self):
        text='data_flow_900001 for fictional@example.test is not active'
        fact={**self.fact,'resource_id':'data_flow_900001','category':'DATA_FLOW','state':'ACTIVE','visible_text_span':text}
        self.assertIsNone(validated_fact(fact,text,self.row,self.identity)[0])


class OrchestrationTests(unittest.TestCase):
    def test_intent_missing_or_conflicting_quote_routes_investigation(self):
        client=object.__new__(LiveLLM);client.intents={};client.intent_diagnostics=[];client.prompt=lambda name:'fixture'
        def complete(role,messages,**kwargs):
            inputs=json.loads(messages[1]['content'])
            return completion(json.dumps({'items':[{'id':k,'authorized':role=='intent','quote':t[:10]} for k,t in inputs.items()]}))
        client.client=SimpleNamespace(complete=complete)
        client.prepare_intents([{'request_text':'Delete my account.'}]*2)
        self.assertEqual(len(client.intents),1)
        self.assertTrue(client.intents['Delete my account.']['disagreement'])
    def test_tool_protocol_and_six_call_ceiling(self):
        client=object.__new__(LiveLLM);client.config=Config();client.intents={};client.prompt=lambda name:'fixture'
        messages_seen=[];choices=[];dispatches=[]
        def complete(role,messages,tools,**kw):
            messages_seen.append(json.loads(json.dumps(messages)));choices.append(kw['tool_choice'])
            if kw['tool_choice']=='none':return completion('{"facts":[]}')
            n=len(messages_seen)
            return completion(None,[{'id':f'call-{n}','type':'function','function':{'name':'resolve_identity','arguments':'{}'}}])
        client.client=SimpleNamespace(complete=complete)
        tools=SimpleNamespace(schemas=lambda:[{'fixture':True}],dispatch=lambda name,args:dispatches.append(name) or {'user_id':'user_900001'})
        result=client.investigate({'request_text':'Delete'},tools,{})
        self.assertEqual(result['tool_calls'],6);self.assertEqual(len(dispatches),6)
        self.assertEqual(choices[0],'required');self.assertEqual(choices[-1],'none')
        second=messages_seen[1]
        self.assertEqual(second[-2]['tool_calls'][0]['id'],second[-1]['tool_call_id'])
    def test_negative_intent_override_gets_bounded_scope_review(self):
        client=object.__new__(LiveLLM);client.config=Config();client.prompt=lambda name:name
        text='Please audit my earlier deletion.'
        client.intents={text:{'regex':True,'primary':{'authorized':True}}}
        def complete(role,messages,tools,**kwargs):
            if kwargs['tool_choice']=='required':
                return completion(None,[{'id':'anchor','type':'function','function':{'name':'resolve_identity','arguments':'{}'}}])
            positive='intent_review' in messages[0]['content']
            return completion(json.dumps({'facts':[],'intent':{'authorized':positive,'quote':'earlier deletion'}}))
        client.client=SimpleNamespace(complete=complete)
        dispatches=[]
        tools=SimpleNamespace(schemas=lambda:[{'function':{'name':'resolve_identity'}}],
            dispatch=lambda *args:dispatches.append(args) or {'user_id':'user_900001'})
        result=client.investigate({'request_text':text},tools,{'investigation_reasons':['intent_disagreement']})
        self.assertTrue(result['intent']['authorized'])
        self.assertFalse(result['initial_intent']['authorized'])
        self.assertEqual(result['tool_calls'],2)
        self.assertEqual(len(dispatches),2)
    def test_validated_investigator_fact_replans_real_engine(self):
        from audit.engine import AuditEngine
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);folder=root/'dataset/evidence/records';folder.mkdir(parents=True)
            text='Customer profile account_900001 for fictional@example.test is present.'
            (folder/'fixture.txt').write_text(text)
            case={'case_id':'fixture_900001','email':'fictional@example.test','request_text':'Delete my account.',
                'audit_at':AT,'requested_at':AT,'reported_at':AT,'reported_status':'COMPLETE'}
            inputs={'deletion_requests':[case],'sample_deletion_requests':[],
                'user_identities':[{'user_id':'user_900001','email':case['email'],'phone':'+12025550199','email_hash':'a'*64,'updated_at':AT}],
                'user_audit_log':[],'system_activity':[],
                'deletion_rules':[{'data_category':'USER_PROFILE','required_action':'DELETE'}],
                'evidence_files':[{'file_id':'fixture_source','file_path':'evidence/records/fixture.txt','captured_at':AT}]}
            fact={'evidence_id':'fixture_source','kind':'observation','resource_id':'account_900001',
                'category':'USER_PROFILE','state':'PRESENT','identifiers':[case['email']],'visible_text_span':text}
            fake=SimpleNamespace(prepare_intents=lambda cases:None,
                classify_intent=lambda text:{'authorized':True,'disagreement':True},
                investigate=lambda *args:{'facts':[fact],'tool_calls':1,'status':'finished'})
            with patch('audit.engine.load_inputs',return_value=inputs),patch('audit.live.LiveLLM',return_value=fake):
                engine=AuditEngine(Config(root=root,live=True,workflow_attribution=False))
                decision=engine.audit(case)
            self.assertEqual(decision.steps[0]['evidence_id'],'fixture_source')
            self.assertEqual(decision.steps[0]['operation'],'REPORT_REMAINING_RECORD')
            self.assertEqual(decision.diagnostics['investigation']['accepted_facts'],1)
    def test_png_is_sent_as_actual_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'fixture.png';p.write_bytes(b'fake_png_for_mock_transport')
            client=object.__new__(LiveLLM);client.config=Config(cache_dir=Path(tmp));client.prompt=lambda name:'fixture'
            seen=[]
            def complete(role,messages,**kw):
                seen.append(messages);return completion('{"facts":[]}')
            client.client=SimpleNamespace(complete=complete)
            with patch('audit.live.subprocess.run',return_value=SimpleNamespace(stdout='extracted')):
                client.read_artifact(p,{'file_id':'fixture','captured_at':AT},'extracted')
            image=seen[0][1]['content'][1]
            self.assertEqual(image['type'],'image_url');self.assertTrue(image['image_url']['url'].startswith('data:image/png;base64,'))


if __name__=='__main__':unittest.main()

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
from audit.providers import ProviderClient, ProviderError, GenerationError, BudgetExceeded, load_dotenv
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
    def test_cooldown_waits_without_spending_retries_tokens_or_http_calls(self):
        clock=[100.0];sleeps=[]
        def sleep(seconds):
            sleeps.append(seconds);clock[0]+=seconds
        http=FakeHTTP([completion()])
        client=ProviderClient(self.config,opener=http,now=lambda:clock[0],sleep=sleep)
        client.cooldowns={target:105 for target in client.roles['reviewer']}
        llm=object.__new__(LiveLLM);llm.config=self.config;llm.client=client
        llm.case_complete('reviewer',[{'role':'user','content':'cooldown fixture'}],max_tokens=10)
        self.assertEqual(sleeps,[5]);self.assertEqual(len(http.bodies),1)
        self.assertEqual(client.stats['live_calls'],1)
        self.assertEqual(client.budget['charged'],30)
        provider=next(iter(client.stats['per_provider'].values()))
        self.assertEqual(provider['charged_tokens'],30)
        self.assertGreaterEqual(provider['reserved_tokens'],30)
        self.assertEqual(provider['unsettled_reserved_tokens'],0)
        self.assertEqual(sum(e['status']=='cooldown_wait' for e in client.events),1)
        # A long cooldown is bounded without issuing a request at a full bucket.
        client.cooldowns={target:clock[0]+601 for target in client.roles['reviewer']}
        client.cooldown_wait_seconds=2
        before=client.budget['charged']
        with self.assertRaisesRegex(ProviderError,'Cooldown wait budget exhausted'):
            llm.case_complete('reviewer',[{'role':'user','content':'bounded cooldown fixture'}],max_tokens=10)
        self.assertEqual(client.budget['charged'],before)
        self.assertEqual(len(http.bodies),1)
        self.assertEqual(sleeps[-1],2)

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
    def test_gemini_options_and_billed_thinking_tokens(self):
        result=completion();result['usage']={'prompt_tokens':100,'completion_tokens':20,'total_tokens':160}
        http=FakeHTTP([result]);c=ProviderClient(self.config,opener=http)
        c.complete('media',[{'role':'user','content':'fixture'}])
        self.assertNotIn('response_format',http.bodies[0]);self.assertNotIn('reasoning_effort',http.bodies[0])
        self.assertEqual(c.stats['input_tokens'],100);self.assertEqual(c.stats['output_tokens'],60)
        self.assertEqual(c.budget['charged'],160)
    def test_native_gemini_protocol_is_isolated_from_openai_cache(self):
        raw={'modelVersion':'gemini-fixture','candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'{}'}]}}],
            'usageMetadata':{'promptTokenCount':100,'candidatesTokenCount':20,'thoughtsTokenCount':40,'totalTokenCount':160}}
        http=FakeHTTP([raw]);c=ProviderClient(self.config,opener=http)
        c.roles['media']=['gemini:gemini-3.8-flash']
        r=c.complete('media',[{'role':'system','content':'fixture'},{'role':'user','content':'fixture'}],request_options={'api_style':'gemini_native'})
        self.assertIn('contents',http.bodies[0]);self.assertIn('systemInstruction',http.bodies[0])
        self.assertEqual(r['choices'][0]['message']['content'],'{}');self.assertEqual(c.stats['output_tokens'],60)
    def test_retry_backoff(self):
        self.settings.write_text(json.dumps({'retries':1}))
        http = FakeHTTP([urllib.error.HTTPError('https://example.test',500,'redacted',{'Retry-After':'3'},None),completion()])
        sleeps=[]; c=ProviderClient(self.config,opener=http,sleep=sleeps.append)
        c.complete('intent',[{'role':'user','content':'retry'}])
        self.assertEqual(sleeps,[3])
        self.assertEqual(len(http.bodies),2)

    def test_429_advances_fallback_without_waiting_and_retains_cooldown(self):
        self.settings.write_text(json.dumps({'retries':2}))
        http=FakeHTTP([urllib.error.HTTPError('https://example.test',429,'redacted',{'Retry-After':'120'},None),completion()])
        sleeps=[];c=ProviderClient(self.config,opener=http,sleep=sleeps.append,now=lambda:100)
        c.complete('intent',[{'role':'user','content':'limited'}])
        self.assertEqual(sleeps,[])
        self.assertEqual([b['model'] for b in http.bodies],['ministral-14b-latest','openai/gpt-oss-20b'])
        self.assertEqual(c.cooldowns['mistral:ministral-14b-latest'],220)
        resumed_http=FakeHTTP([completion()])
        resumed=ProviderClient(self.config,opener=resumed_http,now=lambda:101)
        resumed.complete('intent',[{'role':'user','content':'next'}])
        self.assertEqual(resumed_http.bodies[0]['model'],'openai/gpt-oss-20b')

    def test_numeric_quota_headers_skip_exhausted_target_but_keep_cache_replay(self):
        http=FakeHTTP([completion(),completion()])
        def opener(request,**kwargs):
            response=http(request,**kwargs)
            if len(http.bodies)==1:
                response.headers={'x-ratelimit-remaining-requests-minute':'0',
                    'x-ratelimit-limit-tokens-minute':'30000','X-Secret':'never-save-this'}
            return response
        c=ProviderClient(self.config,opener=opener,now=lambda:100)
        messages=[{'role':'user','content':'first'}]
        c.complete('investigator',messages)
        c.complete('investigator',[{'role':'user','content':'second'}])
        c.complete('investigator',messages)
        self.assertEqual(len(http.bodies),2)
        self.assertEqual(http.bodies[1]['model'],'openai/gpt-oss-120b')
        self.assertEqual(c.tpm['cerebras'],30000)
        self.assertNotIn('never-save-this',c.quota_path.read_text())

    def test_invalid_generation_does_not_disable_the_model(self):
        error=urllib.error.HTTPError('https://example.test',400,'redacted',{},
            io.BytesIO(b'{"error":{"code":"tool_use_failed","message":"do not log this body"}}'))
        http=FakeHTTP([error,completion(),completion()]);c=ProviderClient(self.config,opener=http)
        c.complete('intent',[{'role':'user','content':'first'}])
        c.complete('intent',[{'role':'user','content':'second'}])
        self.assertEqual([b['model'] for b in http.bodies],['ministral-14b-latest','openai/gpt-oss-20b','ministral-14b-latest'])
        self.assertEqual(next(e for e in c.events if e['status']=='error')['error_category'],'tool_use_failed')
        self.assertNotIn('do not log this body',c.ledger.read_text())

    def test_generation_failure_and_repaired_final_are_replayable_without_http(self):
        error=urllib.error.HTTPError('https://example.test',400,'redacted',{},
            io.BytesIO(b'{"error":{"code":"tool_use_failed"}}'))
        c=ProviderClient(self.config,opener=FakeHTTP([error,completion()]))
        c.roles['intent']=['mistral:ministral-14b-latest']
        first=[{'role':'user','content':'initial'}];final=first+[{'role':'user','content':'final format'}]
        with self.assertRaises(GenerationError):c.complete('intent',first)
        c.complete('intent',final)
        http=FakeHTTP([]);resumed=ProviderClient(replace(self.config,cache_only=True),opener=http)
        resumed.roles['intent']=c.roles['intent']
        with self.assertRaises(GenerationError):resumed.complete('intent',first)
        resumed.complete('intent',final)
        self.assertFalse(http.bodies)

    def test_groq_schema_final_turn_serializes_tool_trace_as_untrusted_data(self):
        from audit.response_schemas import SCHEMAS
        c=ProviderClient(self.config,opener=FakeHTTP([completion('{"facts":[]}')]))
        c.roles['investigator']=['groq:openai/gpt-oss-120b'];http=c.opener
        messages=[{'role':'system','content':'fixture'}, {'role':'user','content':'inspect'},
            {'role':'assistant','tool_calls':[{'id':'call-1','type':'function','function':{'name':'get_policy','arguments':'{}'}}]},
            {'role':'tool','tool_call_id':'call-1','content':'{"evidence_id":"fixture_source"}'}]
        c.complete('investigator',messages,None,response_schema=SCHEMAS['investigator'])
        sent=http.bodies[0]['messages']
        self.assertTrue(all(m['role'] in {'system','user'} for m in sent))
        self.assertIn('call-1',sent[-1]['content']);self.assertIn('fixture_source',sent[-1]['content'])
        c.roles['investigator']=['mistral:ministral-14b-latest']
        http.responses.append(completion())
        schemas=[{'type':'function','function':{'name':'get_policy','parameters':{'type':'object','properties':{}}}}]
        c.complete('investigator',[{'role':'user','content':'inspect'}],schemas,
                   tool_choice='required',response_schema=SCHEMAS['investigator'])
        self.assertEqual(http.bodies[-1]['tool_choice'],'required')
        self.assertNotIn('response_format',http.bodies[-1])
    def test_target_errors_fall_back_without_leaking_body(self):
        http = FakeHTTP([urllib.error.HTTPError('https://example.test',401,'secret-test',{},None),
                         urllib.error.HTTPError('https://example.test',403,'secret-test',{},None)])
        c=ProviderClient(self.config,opener=http)
        with self.assertRaises(ProviderError) as error:
            c.complete('intent',[{'role':'user','content':'delete'}])
        self.assertNotIn('secret-test',str(error.exception)); self.assertNotIn('secret-test',c.ledger.read_text())
        self.assertEqual(len(http.bodies),2)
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
        self.assertLessEqual(c.admission_estimate('groq',c.estimate(sent,tools),1600),8000)
        started=next(e for e in c.events if e['status']=='started')
        self.assertEqual(started['reserved_tokens'],c.estimate(sent,tools)+1600)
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
        # With a configured investigator fallback, a full window advances
        # instead of waiting or spending more Groq tokens.
        http=FakeHTTP([completion()]);d.opener=http
        d.roles['investigator']=['groq:openai/gpt-oss-120b','mistral:ministral-14b-latest']
        d.windows['groq']=[[clock[0],8000]]
        before=sum(sleeps)
        d.complete('investigator',[{'role':'user','content':'fixture'}])
        self.assertEqual(http.bodies[0]['model'],'ministral-14b-latest')
        self.assertEqual(sum(sleeps),before)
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
    def test_date_only_timestamp_is_host_timezone_independent(self):
        from audit.models import timestamp
        self.assertEqual(timestamp('2033-05-04').isoformat(),'2033-05-04T00:00:00+00:00')
    def test_date_only_context_normalizes_to_utc_and_shape_is_safe(self):
        text='ORD-900001 | user_900001 | Retain until 04 May 2033'
        fact={'kind':'observation','resource_id':'ORD-900001','reference_id':'ORD-900001',
            'category':'RETENTION_CONTEXT','state':'PRESENT','identifiers':{'user_id':'user_900001'},
            'visible_text_span':text,'retention_until':'2033-05-04','retention_span':'04 May 2033'}
        from audit.semantic import normalize_candidate
        fixed=normalize_candidate(fact,text)
        self.assertEqual(fixed['kind'],'context');self.assertEqual(fixed['resource_id'],'')
        self.assertEqual(fixed['retention_until'],'2033-05-04T00:00:00Z')
        self.assertIsNotNone(validated_fact(fixed,text,self.row,self.identity)[0])
    def test_unresolved_ocr_person_cannot_supply_another_subject_state(self):
        from audit.models import Observation
        from audit.state import reconstruct
        key=('marketing_platform','marketing_900001')
        obs=Observation(*key,'MARKETING_PROFILE','PRESENT','fixture',AT,AT,'fixture',subject_tokens={'email:decoy@example.test'})
        selected,issues=reconstruct(SimpleNamespace(by_resource={key:[obs]},scopes=[]),{key},AT,{'email:fictional@example.test'})
        self.assertFalse(selected);self.assertIn('state_subject_mismatch:marketing_platform/marketing_900001',issues)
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
    def test_png_exact_participant_identity_survives_noisy_ocr(self):
        row={**self.row,'file_path':'evidence/images/fixture.png'}
        span='account_900001 Email fictional@example.test Phone +1 202 555 0199'
        fact={**self.fact,'category':'USER_PROFILE','resource_id':'account_900001','visible_text_span':span}
        ocr='acc0unt_900001 Email fictlonal@example.test Phone +1 202 555 0199'
        valid,reason=validated_fact(fact,ocr,row,self.identity,known_resources={'account_900001'})
        self.assertIsNotNone(valid,reason)
        self.assertEqual(valid['data']['grounding']['resource'],'ocr_exact_or_unique_fuzzy')
    def test_png_fuzzy_ocr_resource_requires_small_bounded_distance(self):
        row={**self.row,'file_path':'evidence/images/fixture.png'}
        fact={**self.fact,'category':'USER_PROFILE','resource_id':'account_900001',
            'visible_text_span':'account_900001 fictional@example.test is present'}
        valid,reason=validated_fact(fact,'account_90000l fictlonal@example.test',row,self.identity,known_resources=set())
        self.assertIsNotNone(valid,reason)
        self.assertIsNone(validated_fact(fact,'unrelated screen',row,self.identity,known_resources=set())[0])
    def test_png_cannot_create_unknown_identity_or_merge_people(self):
        row={**self.row,'file_path':'evidence/images/fixture.png'}
        unknown={**self.fact,'identifiers':['invented@example.test'],
            'visible_text_span':'support_900001 invented@example.test attachment present'}
        self.assertIsNone(validated_fact(unknown,'unrelated screen',row,self.identity,known_resources={'support_900001'})[0])
        unresolved,reason=validated_fact(unknown,'invented@example.test support_900001',row,self.identity,known_resources={'support_900001'})
        self.assertIsNotNone(unresolved,reason)
        self.assertEqual(self.identity.owners(unresolved['subjects']),set())
        mixed={**self.fact,'visible_text_span':self.text+' other@example.test'}
        self.assertIsNone(validated_fact(mixed,'bad OCR',row,self.identity,known_resources={'support_900001'})[0])
    def test_pdf_retention_context_never_invents_deletion_resource(self):
        text='ORD-900001 | user_900001 | Card dispute | Retain until 04 May 2033'
        fact={'kind':'context','resource_id':'','reference_id':'ORD-900001','category':'RETENTION_CONTEXT',
            'state':'PRESENT','identifiers':['user_900001'],'visible_text_span':text,
            'retention_until':'2033-05-04T00:00:00Z','retention_span':'04 May 2033'}
        valid,reason=validated_fact(fact,text,{**self.row,'file_path':'evidence/documents/fixture.pdf'},self.identity)
        self.assertIsNotNone(valid,reason);self.assertEqual(valid['resource_id'],'')
        self.assertEqual(valid['data']['retention_until'],'2033-05-04T00:00:00Z')
        fact['visible_text_span']='ORD-900001 | user_900001 | invented retained record'
        self.assertIsNone(validated_fact(fact,text,self.row,self.identity)[0])
    def test_negative_process_state_not_accepted_as_active(self):
        text='data_flow_900001 for fictional@example.test is not active'
        fact={**self.fact,'resource_id':'data_flow_900001','category':'DATA_FLOW','state':'ACTIVE','visible_text_span':text}
        self.assertIsNone(validated_fact(fact,text,self.row,self.identity)[0])


class OrchestrationTests(unittest.TestCase):
    def test_unresolved_positive_intake_gets_bounded_focused_scope_review(self):
        for initial in (None, {'authorized':None,'quote':'my contact fields'}):
            with self.subTest(initial=initial):
                client=object.__new__(LiveLLM);client.config=Config();client.prompt=lambda name:name
                text='Erase my contact fields, retain the shared thread.'
                client.intents={text:{'regex':True,'primary':{'authorized':None}}}
                def complete(role,messages,tools,**kwargs):
                    if kwargs['tool_choice']=='required':
                        return completion(None,[{'id':'anchor','type':'function','function':{'name':'resolve_identity','arguments':'{}'}}])
                    scoped='intent_review' in messages[0]['content']
                    return completion(json.dumps({'facts':[],'intent':{'authorized':True,'quote':'my contact fields'} if scoped else initial}))
                client.client=SimpleNamespace(complete=complete)
                dispatches=[]
                tools=SimpleNamespace(schemas=lambda:[{'function':{'name':'resolve_identity'}}],
                                     dispatch=lambda *args:dispatches.append(args) or {'user_id':'user_900001'})
                result=client.investigate({'request_text':text},tools,{'investigation_reasons':['intent_disagreement','unclear_intent']})
                self.assertTrue(result['intent']['authorized']);self.assertEqual(result['initial_intent'],initial)
                self.assertEqual(result['tool_calls'],2);self.assertEqual(len(dispatches),2)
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
                review_plan=lambda *args:{'flags':[], 'handoff':[], 'status':'abstained'},
                classify_intent=lambda text:{'authorized':True,'disagreement':True},
                investigate=lambda *args:{'facts':[fact],'tool_calls':1,'status':'finished'})
            with patch('audit.engine.load_inputs',return_value=inputs),patch('audit.live.LiveLLM',return_value=fake):
                engine=AuditEngine(Config(root=root,live=True,workflow_attribution=False))
                decision=engine.audit(case)
            self.assertEqual(decision.steps[0]['evidence_id'],'fixture_source')
            self.assertEqual(decision.steps[0]['operation'],'REPORT_REMAINING_RECORD')
            self.assertEqual(decision.diagnostics['investigation']['accepted_facts'],1)
    def test_pdf_uses_clean_text_without_rendering_or_ocr(self):
        client=object.__new__(LiveLLM);client.config=Config();client.prompt=lambda name:name
        seen=[]
        client.client=SimpleNamespace(complete=lambda role,messages,**kw:seen.append(messages) or completion('{"facts":[]}'))
        with patch('audit.live.subprocess.run') as process:
            client.read_artifact(Path('fixture.pdf'),{'file_id':'fixture','captured_at':AT},'Clean page one\fClean page two')
            process.assert_not_called()
        self.assertEqual(seen[0][0]['content'],'document')
        self.assertIsInstance(seen[0][1]['content'],str)
        self.assertIn('Clean page one',seen[0][1]['content'])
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


class DefaultCLITests(unittest.TestCase):
    def parse(self,*argv):
        import argparse
        from audit.cli import add_live_arguments
        parser=argparse.ArgumentParser();add_live_arguments(parser)
        return parser.parse_args(argv)
    def test_no_flags_load_dotenv_and_select_full_agent(self):
        from audit.cli import live_config
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'.env').write_text('GEMINI_API_KEY=fixture-local-key\n')
            with patch.dict(os.environ,{},clear=True),patch('audit.cli.Config',side_effect=lambda **kw:Config(root=root,**kw)):
                cfg=live_config(self.parse(),'full')
            self.assertTrue(cfg.live);self.assertFalse(cfg.cache_only);self.assertEqual(cfg.execution_mode,'auto')
    def test_no_keys_replays_cache_or_warns_loudly(self):
        from audit.cli import live_config
        from contextlib import redirect_stderr
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with patch.dict(os.environ,{},clear=True),patch('audit.cli.Config',side_effect=lambda **kw:Config(root=root,**kw)):
                warning=io.StringIO()
                with redirect_stderr(warning):cfg=live_config(self.parse(),'full')
                self.assertFalse(cfg.live);self.assertIn('DETERMINISTIC FALLBACK',warning.getvalue())
                cache=root/'.cache/audit/live';cache.mkdir(parents=True);(cache/'fixture.json').write_text('{}')
                cfg=live_config(self.parse(),'full')
                self.assertTrue(cfg.live);self.assertTrue(cfg.cache_only)
    def test_explicit_cache_only_keeps_cache_miss_visible(self):
        from audit.cli import build_engine
        cfg=Config(live=True,cache_only=True,execution_mode='cache')
        with patch('audit.engine.AuditEngine',side_effect=ProviderError('cache miss')):
            with self.assertRaises(ProviderError):build_engine(cfg)
    def test_history_rows_keep_logical_system_time_and_capture_cutoff(self):
        index=object.__new__(EvidenceIndex);index.by_resource=defaultdict(list);index.links=[];index.edges=[];index.documents={};index.scopes=[]
        row={'file_id':'fixture','captured_at':'2026-01-05T00:00:00Z'}
        doc={'snapshots':[{'data_store':'history_storage_service','collection':'operational_record_history',
            'captured_at':row['captured_at'],'records':[{'system':'account_service','resource_id':'account_900001',
            'record_type':'USER_PROFILE','recorded_at':AT,'result':'NOT_FOUND','lookup_value':'fictional@example.test'}]}]}
        index._json(doc,row)
        observation=index.by_resource['account_service','account_900001'][0]
        self.assertEqual(observation.category,'USER_PROFILE');self.assertEqual(observation.observed_at,AT)
        self.assertEqual(observation.state,'ABSENT');self.assertFalse(observation.eligible('2026-01-02T00:00:00Z'))
        self.assertFalse(index.by_resource['history_storage_service','account_900001'])
    def test_failed_operation_trace_can_link_ownership_without_proving_state(self):
        index=object.__new__(EvidenceIndex);index.by_resource=defaultdict(list);index.links=[];index.edges=[];index.documents={}
        index.new_ownership_sources=[]
        row={'file_id':'fixture','captured_at':AT}
        index._log('2026-01-01T00:00:00Z service=account_service trace_id=trace-1 event=delete_started resource_id=account_900001 email=fictional@example.test',row)
        self.assertFalse(index.by_resource)
        self.assertTrue(any(link.key==('account_service','account_900001') for link in index.links))


if __name__=='__main__':unittest.main()

"""Replay must not change with provider availability, case order or machine cache."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit.config import Config
from audit.engine import AuditEngine
from audit.evidence_index import EvidenceIndex
from audit.live import LiveLLM
from audit.models import Decision
from audit.providers import ProviderClient, ProviderError
from audit.requests import tool_turn
from test_live import FakeHTTP, completion
import urllib.error
from collections import defaultdict


class ReproducibilityTests(TestCase):
    def test_pinned_fallback_survives_later_primary_cache_and_cooldowns(self):
        with TemporaryDirectory() as tmp,patch.dict(os.environ,{'MISTRAL_API_KEY':'fixture','GROQ_API_KEY':'fixture'}):
            root=Path(tmp);settings=root/'config.json';settings.write_text('{"retries":0}')
            cfg=Config(root=root,live=True,llm_config=settings)
            http=FakeHTTP([urllib.error.HTTPError('https://example.test',503,'fixture',{},None),
                           completion('{"source":"fallback"}'),completion('{"source":"primary"}')])
            c=ProviderClient(cfg,opener=http)
            messages=[{'role':'user','content':'fixed input'}]
            first=c.complete('intent',messages)
            c.roles['intent']=['mistral:ministral-14b-latest'];c.cooldowns={}
            c.complete('intent',messages)  # Same wire request now has a primary response.
            resumed=ProviderClient(cfg,opener=FakeHTTP([]))
            resumed.cooldowns={target:10**12 for target in resumed.roles['intent']}
            self.assertEqual(first,resumed.complete('intent',messages))
            # A clean root needs only the semantic response bundle, no runtime cache.
            records={p.stem:json.loads(p.read_text()) for p in (cfg.cache_dir/'requests').glob('*.json')}
            clean=root/'clean';bundle=clean/'code/replay/responses.json';bundle.parent.mkdir(parents=True)
            bundle.write_text(json.dumps({'requests':records}))
            with patch.dict(os.environ,{},clear=True):
                replay=ProviderClient(Config(root=clean,live=True,cache_only=True,execution_mode='auto'),opener=FakeHTTP([]))
                self.assertEqual(first,replay.complete('intent',messages))
                self.assertEqual(replay.stats['live_calls'],0)
                with self.assertRaisesRegex(ProviderError,'shipped replay snapshot'):
                    replay.complete('intent',[{'role':'user','content':'not in the snapshot'}])

    def test_keyless_replay_cannot_overwrite_the_curated_usage_report(self):
        from main import usage_report_path
        root=Path('/repo')
        keyless=Config(root=root,live=True,cache_only=True,execution_mode='auto',run_id='audit-agent')
        self.assertEqual(usage_report_path(keyless),keyless.cache_dir/'runs'/'audit-agent'/'usage_report.md')
        for mode,cache_only in (('live',False),('cache',True)):
            config=Config(root=root,live=True,cache_only=cache_only,execution_mode=mode)
            self.assertEqual(usage_report_path(config),root/'code'/'evaluation'/'usage_report.md')

    def test_case_overlay_preserves_replan_facts_without_cross_case_writes(self):
        base=object.__new__(EvidenceIndex)
        base.by_resource=defaultdict(list);base.links=[];base.edges=[]
        base.context_facts=[];base.new_ownership_sources=[]
        engine=object.__new__(AuditEngine);engine.config=Config(live=True)
        engine.index=base;engine.workflow=object();engine.inputs={};engine.identity=None;engine.token_owners={}
        counts=[]
        def audit(case,mode,investigated,*args):
            if not investigated:
                counts.append(len(engine.index.context_facts))
                engine.index.context_facts.append({'case':case['case_id']})
                return engine.audit(case,_investigated=True)
            return Decision(case['case_id'],'COMPLETE',[],{'local_facts':len(engine.index.context_facts)})
        engine._audit=audit
        with patch('audit.engine.WorkflowAttribution'):
            for cid in ('fixture_b','fixture_a','fixture_b'):
                self.assertEqual(engine.audit({'case_id':cid}).diagnostics['local_facts'],1)
        self.assertEqual(counts,[0,0,0]);self.assertEqual(base.context_facts,[])

    def test_no_key_case_cache_miss_is_a_loud_unavailable_stage(self):
        llm=object.__new__(LiveLLM);llm.config=Config(live=True,cache_only=True)
        llm.intents={};llm.prompt=lambda name:'fixture'
        def missing(*args,**kwargs):raise ProviderError('investigator: cache miss across configured provider chain')
        llm.client=SimpleNamespace(events=[],complete=missing)
        tools=SimpleNamespace(schemas=lambda:[])
        import io
        from contextlib import redirect_stderr
        warning=io.StringIO()
        with redirect_stderr(warning):
            result=llm.investigate({'case_id':'fixture_a','request_text':'Delete me'},tools,
                                   {'investigation_reasons':['artifact_only_evidence']})
        self.assertEqual(result['status'],'unavailable');self.assertEqual(result['reason_type'],'cache_miss')
        self.assertEqual(result['facts'],[]);self.assertIn('STAGE UNAVAILABLE',warning.getvalue())

    def test_mixed_investigation_reserves_an_independent_consent_check(self):
        llm=object.__new__(LiveLLM);llm.config=Config();llm.prompt=lambda name:name
        text='Please permanently delete my account.'
        llm.intents={text:{'regex':True,'primary':{'authorized':True}}}
        inspected=[];dispatches=[]
        def complete(role,messages,tools,**kwargs):
            focused='intent_review' in messages[0]['content']
            inspected.append((focused,json.loads(messages[1]['content'])))
            if kwargs['tool_choice']!='none':
                name='resolve_identity' if focused else 'get_policy'
                return completion(None,[{'id':'raw','type':'function','function':{'name':name,'arguments':'{}'}}])
            return completion(json.dumps({'facts':[],'intent':{'authorized':focused,'quote':'permanently delete my account'}}))
        llm.client=SimpleNamespace(events=[],complete=complete)
        tools=SimpleNamespace(schemas=lambda:[{'function':{'name':'resolve_identity'}},{'function':{'name':'get_policy'}}],
                              dispatch=lambda *args:dispatches.append(args) or {'policy':'retain audit records'})
        result=llm.investigate({'request_text':text},tools,{'user_id':'user_900001',
            'investigation_reasons':['intent_disagreement','artifact_only_evidence']})
        self.assertEqual(len(dispatches),6);self.assertEqual(result['tool_calls'],6)
        self.assertTrue(result['intent']['authorized']);self.assertTrue(result['scope_review'])
        focused=[payload for yes,payload in inspected if yes]
        self.assertTrue(focused);self.assertEqual(focused[0]['reasons'],['intent_disagreement'])
        self.assertEqual(focused[0]['artifacts'],[])

    def test_policy_retention_cannot_negate_an_affirmative_deletion_quote(self):
        case={'case_id':'fixture_consent','email':'fictional@example.test','request_text':'Delete my account permanently.',
              'audit_at':'2026-01-01T00:00:00Z','requested_at':'2026-01-01T00:00:00Z','reported_at':'2026-01-01T00:00:00Z'}
        inputs={'deletion_requests':[case],'sample_deletion_requests':[],'user_audit_log':[],
                'system_activity':[],'deletion_rules':[],'evidence_files':[],
                'user_identities':[{'user_id':'user_900001','email':case['email'],'phone':'','email_hash':'','updated_at':case['audit_at']}]}
        fake=SimpleNamespace(prepare_intents=lambda cases:None,
            classify_intent=lambda text:{'authorized':True,'disagreement':True,'primary':{'authorized':True}},
            review_plan=lambda *args:{'flags':[],'handoff':[],'status':'abstained'},
            investigate=lambda *args:{'status':'finished','tool_calls':1,'facts':[],
                'intent':{'authorized':False,'quote':'Delete my account permanently'},'notes':'Audit records must be retained'})
        with patch('audit.engine.load_inputs',return_value=inputs),patch('audit.live.LiveLLM',return_value=fake):
            result=AuditEngine(Config(live=True,workflow_attribution=False)).audit(case)
        self.assertEqual(result.deletion_status,'COMPLETE')
        self.assertFalse(result.diagnostics['investigation']['intent_accepted'])
        self.assertIn('affirmative',result.diagnostics['investigation']['rejected_intent'])

    def test_tool_trace_ids_and_arguments_are_provider_independent(self):
        def message(identifier,arguments):
            return {'role':'assistant','content':None,'tool_calls':[{'id':identifier,'type':'function',
                    'function':{'name':'search_evidence','arguments':arguments}}]}
        a=tool_turn(message('provider-call-1','{"limit":2,"query":"fixture"}'),0,'i')
        b=tool_turn(message('other-call-999','{"query":"fixture","limit":2}'),0,'i')
        self.assertEqual(a,b);self.assertEqual(a[1][0]['id'],'i00000001')

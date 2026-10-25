"""Replay must not change with provider availability, case order or machine cache."""
import gzip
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
            clean=root/'clean';bundle=clean/'code/replay/responses.json.gz';bundle.parent.mkdir(parents=True)
            bundle.write_bytes(gzip.compress(json.dumps({'requests':records}).encode(),mtime=0))
            with patch.dict(os.environ,{},clear=True):
                replay=ProviderClient(Config(root=clean,live=True,cache_only=True,execution_mode='auto'),opener=FakeHTTP([]))
                self.assertEqual(first,replay.complete('intent',messages))
                self.assertEqual(replay.stats['live_calls'],0)
                with self.assertRaisesRegex(ProviderError,'shipped replay snapshot'):
                    replay.complete('intent',[{'role':'user','content':'not in the snapshot'}])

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

    def test_tool_trace_ids_and_arguments_are_provider_independent(self):
        def message(identifier,arguments):
            return {'role':'assistant','content':None,'tool_calls':[{'id':identifier,'type':'function',
                    'function':{'name':'search_evidence','arguments':arguments}}]}
        a=tool_turn(message('provider-call-1','{"limit":2,"query":"fixture"}'),0,'i')
        b=tool_turn(message('other-call-999','{"query":"fixture","limit":2}'),0,'i')
        self.assertEqual(a,b);self.assertEqual(a[1][0]['id'],'i00000001')

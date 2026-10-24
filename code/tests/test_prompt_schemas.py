"""Prompt schemas, abstentions and transport capability boundaries agree."""
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch
import json
import re
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit.config import Config
from audit.providers import ProviderClient
from audit.response_schemas import SCHEMAS, validate_shape
from audit.live import LiveLLM
from audit.semantic import normalize_candidate, validated_fact
from audit.identity import IdentityIndex
from types import SimpleNamespace
from test_live import completion, FakeHTTP


class PromptSchemaTests(unittest.TestCase):
    def test_all_prompts_have_the_actual_schema_and_one_valid_example(self):
        root=Config().root/'code/prompts'
        self.assertEqual({p.stem for p in root.glob('*.md')},set(SCHEMAS))
        for name,schema in SCHEMAS.items():
            text=(root/(name+'.md')).read_text()
            for heading in ('# Role','# Inputs','# Rules','# Exact JSON output schema','# Refuse or abstain','# Short fictional example'):
                self.assertIn(heading,text,name)
            literal=json.loads(re.search(r'```json\n(.*?)\n```',text,re.S)[1])
            self.assertEqual(literal,schema,name)
            example=text.split('# Short fictional example\n')[1].split('Output: ')[-1].strip()
            if not example.startswith('{'):
                example=example[example.index('{'):]
            self.assertTrue(validate_shape(json.loads(example),schema),name)

    def test_injected_steps_and_wrong_types_never_match_candidate_schema(self):
        self.assertTrue(validate_shape({'facts':[]},SCHEMAS['investigator']))
        for value in ({'facts':[],'steps':[]}, {'facts':'[]'}, {'facts':[{'deletion_status':'COMPLETE'}]}):
            self.assertFalse(validate_shape(value,SCHEMAS['investigator']))

    def test_one_invalid_media_candidate_preserves_independent_valid_facts(self):
        fact={'kind':'observation','resource_id':'account_900001','category':'USER_PROFILE',
              'state':'PRESENT','identifiers':['fictional@example.test'],
              'visible_text_span':'account_900001 fictional@example.test present'}
        value={'facts':[fact,{**fact,'resource_id':'user_900001'}]}
        llm=object.__new__(LiveLLM);llm.config=Config();llm.prompt=lambda name:'fixture'
        llm.client=SimpleNamespace(complete=lambda *a,**kw:completion(json.dumps(value)))
        pages=llm.read_artifact(Path('fixture.pdf'),{'file_id':'fixture','captured_at':'2026-01-01T00:00:00Z'},fact['visible_text_span'])
        self.assertEqual(pages[0]['facts'],[fact])
        self.assertEqual(pages[0]['rejected_fact_shapes'],1)
        self.assertTrue(pages[0]['invalid_shape'])

    def test_one_invalid_intent_item_does_not_discard_other_quotes(self):
        llm=object.__new__(LiveLLM);llm.intents={};llm.intent_diagnostics=[];llm.prompt=lambda name:'fixture'
        def complete(role,messages,**kwargs):
            texts=json.loads(messages[1]['content'])
            return completion(json.dumps({'items':[{'id':key,'authorized':True if 'account' in text else 'invalid',
                                                    'quote':text} for key,text in texts.items()]}))
        llm.client=SimpleNamespace(complete=complete)
        llm.prepare_intents([{'request_text':'Delete my account.'},{'request_text':'Unclear request.'}])
        self.assertFalse(llm.intents['Delete my account.']['disagreement'])
        self.assertTrue(llm.intents['Unclear request.']['disagreement'])

    def test_subject_recovered_from_local_span_still_needs_ocr_pair_proof(self):
        at='2026-01-01T00:00:00Z'
        identity=IdentityIndex([{'user_id':'user_900001','email':'fictional@example.test',
                                'phone':'','email_hash':'','updated_at':at}],[])
        text='account_900001 user_900001 fictional@example.test present'
        fact={'kind':'observation','resource_id':'account_900001','category':'USER_PROFILE',
              'state':'PRESENT','identifiers':['account_900001'],'visible_text_span':text}
        fixed=normalize_candidate(fact,text,True)
        row={'file_id':'fixture','captured_at':at,'file_path':'fixture.png'}
        self.assertIsNotNone(validated_fact(fixed,text,row,identity)[0])
        self.assertIsNone(validated_fact(fixed,'account_900001 other-person screen',row,identity)[0])

    def test_uploaded_attachment_context_is_observation_only_with_source_structure(self):
        text='support_900001 fictional@example.test Attachment properties Uploader Customer'
        fact={'kind':'context','resource_id':'support_900001','category':'SUPPORT_MESSAGE',
              'state':'PRESENT','identifiers':['fictional@example.test'],'visible_text_span':text}
        fixed=normalize_candidate(fact,text)
        self.assertEqual((fixed['kind'],fixed['category']),('observation','SUPPORT_ATTACHMENT'))
        self.assertEqual(normalize_candidate(fact,'support_900001 ordinary business reference')['kind'],'context')

    def test_schema_is_in_transport_and_cache_identity(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ',{'MISTRAL_API_KEY':'fixture'}):
            cfg=Config(root=Path(tmp))
            http=FakeHTTP([completion(),completion()]); client=ProviderClient(cfg,opener=http)
            messages=[{'role':'user','content':'fixture'}]
            client.complete('reviewer',messages,response_schema=SCHEMAS['plan_reviewer'])
            schema2={**SCHEMAS['plan_reviewer'],'title':'changed'}
            client.complete('reviewer',messages,response_schema=schema2)
            self.assertEqual(len(http.bodies),2)
            self.assertEqual(http.bodies[0]['response_format']['json_schema']['schema'],SCHEMAS['plan_reviewer'])

    def test_groq_and_cerebras_tool_turns_omit_response_format(self):
        for provider,model in [('groq','openai/gpt-oss-120b'),('cerebras','gpt-oss-120b')]:
            with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ',{'GROQ_API_KEY':'fixture','CEREBRAS_API_KEY':'fixture'}):
                p=Path(tmp)/'config.json';p.write_text(json.dumps({'roles':{'investigator':[provider+':'+model]}}))
                cfg=Config(root=Path(tmp),llm_config=p)
                http=FakeHTTP([completion(),completion()]);client=ProviderClient(cfg,opener=http)
                messages=[{'role':'user','content':'fixture'}]
                tool=[{'type':'function','function':{'name':'resolve_identity','parameters':{'type':'object','properties':{}}}}]
                client.complete('investigator',messages,tool,max_tokens=100,response_schema=SCHEMAS['investigator'])
                self.assertNotIn('response_format',http.bodies[0])
                client.complete('investigator',messages,None,max_tokens=100,response_schema=SCHEMAS['investigator'])
                self.assertEqual(http.bodies[1]['response_format']['type'],'json_schema')


if __name__=='__main__':unittest.main()

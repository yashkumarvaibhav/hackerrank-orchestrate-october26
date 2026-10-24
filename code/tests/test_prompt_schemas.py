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

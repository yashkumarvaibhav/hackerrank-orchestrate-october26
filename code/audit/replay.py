"""Content-addressed semantic requests, independent of provider availability."""
import copy
import gzip
import hashlib
import json
from .requests import canonical_json


class ReplayStore:
    def __init__(self, config):
        self.directory=config.cache_dir/'requests'
        bundled=config.root/'code/replay/responses.json.gz'
        self.exclusive = config.cache_only and config.execution_mode=='auto' and bundled.exists()
        self.bundled=json.loads(gzip.decompress(bundled.read_bytes()))['requests'] if bundled.exists() else {}

    def key(self, role, messages, tools, max_tokens, tool_choice, request_options, response_schema, roles, options):
        value={'version':1,'role':role,'messages':messages,'tools':tools,'max_tokens':max_tokens,
               'tool_choice':tool_choice,'request_options':{k:v for k,v in (request_options or {}).items() if k!='timeout_seconds'},'response_schema':response_schema,
               'configured_models':roles,'generation_options':{k:{a:b for a,b in v.items() if a!='timeout_seconds'}
                    for k,v in options.items() if k.endswith(':'+role)}}
        return hashlib.sha256(canonical_json(value).encode()).hexdigest()

    def get(self, key):
        path=self.directory/(key+'.json')
        value=self.bundled.get(key) if self.exclusive else json.loads(path.read_text()) if path.exists() else self.bundled.get(key)
        return copy.deepcopy(value)

    def save(self, key, value):
        from .providers import atomic_json
        path=self.directory/(key+'.json')
        if not path.exists():
            atomic_json(path,value)

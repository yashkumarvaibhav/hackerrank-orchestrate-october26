"""Content-addressed semantic requests, independent of provider availability."""
from __future__ import annotations
from typing import TYPE_CHECKING

import copy
import hashlib
import json
from .requests import canonical_json

if TYPE_CHECKING:
    from .config import Config


class ReplayStore:
    def __init__(self, config: Config) -> None:
        self.directory=config.cache_dir/'requests'
        bundled=config.root/'code/replay/responses.json'
        self.exclusive = config.cache_only and config.execution_mode=='auto' and bundled.exists()
        self.bundled=json.loads(bundled.read_text())['requests'] if bundled.exists() else {}

    def key(self, role: str, messages: list[dict], tools: list[dict] | None, max_tokens: int, tool_choice: str,
            request_options: dict | None, response_schema: dict | None, roles: list[str], options: dict) -> str:
        value={'version':1,'role':role,'messages':messages,'tools':tools,'max_tokens':max_tokens,
               'tool_choice':tool_choice,'request_options':{k:v for k,v in (request_options or {}).items() if k!='timeout_seconds'},'response_schema':response_schema,
               'configured_models':roles,'generation_options':{k:{a:b for a,b in v.items() if a!='timeout_seconds'}
                    for k,v in options.items() if k.endswith(':'+role)}}
        return hashlib.sha256(canonical_json(value).encode()).hexdigest()

    def get(self, key: str) -> dict | None:
        path=self.directory/(key+'.json')
        value=self.bundled.get(key) if self.exclusive else json.loads(path.read_text()) if path.exists() else self.bundled.get(key)
        return copy.deepcopy(value)

    def save(self, key: str, value: dict) -> None:
        from .providers import atomic_json
        path=self.directory/(key+'.json')
        if not path.exists():
            atomic_json(path,value)

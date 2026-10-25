"""Canonical agent input and provider-independent tool trace identifiers."""
from __future__ import annotations
from typing import Any
import json


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def tool_turn(message: dict, round_no: int, stage: str) -> tuple[dict, list[dict]]:
    calls=[]
    for index, original in enumerate(message.get('tool_calls') or []):
        call=dict(original)
        call['id']=stage+str(round_no*100+index+1).zfill(8)
        fn=dict(call.get('function') or {})
        try:
            fn['arguments']=canonical_json(json.loads(fn.get('arguments','{}')))
        except (ValueError,TypeError):
            pass
        call['function']=fn
        calls.append(call)
    return {'role':'assistant','content':message.get('content'),'tool_calls':calls}, calls

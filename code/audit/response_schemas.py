"""Shared prompt/transport contracts. Shape checks never replace source grounding."""
from __future__ import annotations
from typing import Any
from copy import deepcopy
import json
from .semantic import CATEGORIES
from .models import RESOURCE
import re


def obj(properties: dict, required: list[str] | None = None) -> dict:
    return {'type':'object', 'properties':properties,
            'required':list(properties) if required is None else required, 'additionalProperties':False}


STRING = {'type':'string'}
INTENT_VALUE = obj({'authorized':{'type':['boolean','null']}, 'quote':STRING})
INTENT_SCHEMA = obj({'items':{'type':'array','items':obj({'id':STRING, **INTENT_VALUE['properties']})}})
FACT = obj({
    'kind':{'type':'string','enum':['observation','ownership','context']},
    'resource_id':{'type':'string','pattern':'^(?:'+RESOURCE.pattern.replace(r'\b','')+')?$','description':'Exact typed deletion resource ID, or empty only for context; user IDs, ticket labels, filenames and order IDs are not resources.'}, 'reference_id':STRING,
    'category':{'type':'string','enum':sorted(CATEGORIES|{'RETENTION_CONTEXT','BUSINESS_CONTEXT'})},
    'state':{'type':'string','enum':['PRESENT','ABSENT','REDACTED','ANONYMIZED','ACTIVE','DISABLED','BLOCKED','UNKNOWN']},
    'identifiers':{'type':'array','items':STRING}, 'visible_text_span':STRING,
    'observed_at':STRING, 'date_span':STRING, 'retention_until':STRING, 'retention_span':STRING,
    'fields':obj({k:{'type':['string','null','boolean','number']} for k in (
        'name','email','phone','email_hash','customer_reference','user_id','subject_id',
        'customer_id','account_id','subject_reference','stable_user_id')}, []),
}, ['kind','resource_id','category','state','identifiers','visible_text_span'])
MEDIA_SCHEMA = obj({'facts':{'type':'array','items':FACT}})
INVESTIGATOR_FACT = deepcopy(FACT)
INVESTIGATOR_FACT['properties']['evidence_id'] = STRING
INVESTIGATOR_FACT['required'].append('evidence_id')
INVESTIGATOR_SCHEMA = obj({
    'facts':{'type':'array','items':INVESTIGATOR_FACT},
    'intent':{'anyOf':[{'type':'null'},INTENT_VALUE]}, 'notes':STRING,
}, ['facts'])
REVIEWER_SCHEMA = obj({'flags':{'type':'array', 'maxItems':4, 'items':obj({
    'kind':{'type':'string','enum':['possible_missing_resource','policy_mismatch','unsupported_step','ok']},
    'system_id':STRING,'resource_id':STRING,
    'evidence_ids':{'type':'array','items':STRING,'maxItems':6}, 'reason':STRING,
})}})
SCHEMAS = {'intent':INTENT_SCHEMA, 'intent_review':INVESTIGATOR_SCHEMA,
           'media':MEDIA_SCHEMA, 'document':MEDIA_SCHEMA, 'investigator':INVESTIGATOR_SCHEMA,
           'alias_search':obj({'facts':{'type':'array','items':INVESTIGATOR_FACT}}),
           'plan_reviewer':REVIEWER_SCHEMA}


def validate_shape(value: Any, schema: dict) -> bool:
    """The small schema subset used here; reject additional keys even on replay."""
    if 'anyOf' in schema:
        return any(validate_shape(value, branch) for branch in schema['anyOf'])
    kinds = schema.get('type', [])
    if isinstance(kinds, str): kinds = [kinds]
    matches = {'null':value is None, 'boolean':type(value) is bool, 'string':isinstance(value,str),
               'array':isinstance(value,list), 'object':isinstance(value,dict),
               'number':type(value) in (int,float), 'integer':type(value) is int}
    if kinds and not any(matches[k] for k in kinds): return False
    if 'enum' in schema and value not in schema['enum']: return False
    if 'pattern' in schema and (not isinstance(value,str) or not re.search(schema['pattern'],value)): return False
    if isinstance(value, dict):
        props = schema.get('properties',{})
        if set(schema.get('required',[]))-set(value): return False
        if schema.get('additionalProperties') is False and set(value)-set(props): return False
        return all(validate_shape(v,props[k]) for k,v in value.items() if k in props)
    if isinstance(value, list):
        if len(value)>schema.get('maxItems',float('inf')): return False
        return all(validate_shape(v,schema['items']) for v in value)
    return True


def schema_text(name: str) -> str:
    return json.dumps(SCHEMAS[name], ensure_ascii=False, separators=(',',':'))

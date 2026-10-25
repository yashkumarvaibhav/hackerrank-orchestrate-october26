"""Live semantic intake and bounded tool investigation; code owns all audit decisions."""
from __future__ import annotations
from typing import Any, TYPE_CHECKING

import base64
import hashlib
import json
import subprocess
import sys
from .providers import ProviderClient, ProviderError, GenerationError, BudgetExceeded, CooldownPending, parse_json, atomic_json
from .requests import canonical_json, tool_turn
from .llm import fallback_intent
from .models import RESOURCE
from .response_schemas import SCHEMAS, validate_shape

if TYPE_CHECKING:
    from pathlib import Path
    from .config import Config
    from .models import Row
    from .tools import AuditTools


class _StageTools:
    """Count actual dispatches even if a later completion is unavailable."""
    def __init__(self, tools: AuditTools) -> None:
        self.tools, self.calls = tools, 0

    def __getattr__(self, name):
        return getattr(self.tools, name)

    def dispatch(self, *args: Any) -> Any:
        self.calls += 1
        return self.tools.dispatch(*args)


class LiveLLM:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.client = ProviderClient(config)
        self.intents = {}
        self.artifact_diagnostics = []
        self.intent_diagnostics = []

    @property
    def stats(self) -> dict:
        return self.client.stats

    def prompt(self, name: str) -> str:
        return (self.config.root / 'code' / 'prompts' / (name + '.md')).read_text()

    def prepare_intents(self, cases: list[Row], batch_size: int = 12) -> None:
        texts = sorted({c['request_text'] for c in cases})
        for start in range(0, len(texts), batch_size):
            batch = texts[start:start+batch_size]
            inputs = {hashlib.sha256(t.encode()).hexdigest()[:16]: t for t in batch}
            messages = [{'role':'system','content':self.prompt('intent')},
                        {'role':'user','content':json.dumps(inputs, ensure_ascii=False)}]
            results, failures = {}, {}
            for role in ['intent', 'comparison']:
                try:
                    response = self.client.complete(role, messages, max_tokens=1300, response_schema=SCHEMAS['intent'])
                except (ProviderError, BudgetExceeded) as exc:
                    failures[role] = self._unavailable(exc,0,stage=role)
                    results[role]={}
                    continue
                try:
                    output = parse_json(response['choices'][0]['message'].get('content'))
                    if set(output) != {'items'} or not isinstance(output['items'], list):
                        raise ValueError('Invalid intent response shape')
                    items = output.get('items', [])
                    counts = {key: sum(isinstance(x,dict) and x.get('id') == key for x in items) for key in inputs}
                    accepted = {}
                    for item in items:
                        if not validate_shape(item, SCHEMAS['intent']['properties']['items']['items']):
                            continue
                        key = item.get('id'); authorized = item.get('authorized'); quote = item.get('quote')
                        if key in inputs and counts[key] == 1 and (type(authorized) is bool or authorized is None) and isinstance(quote,str) and quote and quote in inputs[key]:
                            accepted[key] = {'authorized':authorized, 'quote':quote}
                    results[role] = accepted
                except (ValueError, TypeError):
                    results[role] = {}
            for key, text in inputs.items():
                if failures:
                    self.__dict__.setdefault('intent_failures', {})[text] = failures
                else:
                    self.__dict__.get('intent_failures', {}).pop(text, None)
                primary, comparison = results['intent'].get(key), results['comparison'].get(key)
                regex, _ = fallback_intent(text)
                disagreement = (primary is None or comparison is None or primary['authorized'] != comparison['authorized']
                                or primary['authorized'] != regex or primary['authorized'] is None)
                self.intents[text] = {'primary':primary, 'comparison':comparison, 'regex':regex, 'disagreement':disagreement,
                                     'authorized':primary['authorized'] if primary else regex}
                if disagreement:
                    self.intent_diagnostics.append({'text_hash':key, **self.intents[text]})

            if hasattr(self.client,'run_dir'):
                atomic_json(self.client.run_dir/'intent_progress.json',{'stage':'intent','completed':len(self.intents),'total':len(texts),'comparison':self.intent_summary})

    @property
    def intent_summary(self) -> dict:
        values = list(self.intents.values())
        return {'unique_texts':len(values), 'flagged_texts':sum(v['disagreement'] for v in values),
            'primary_valid':sum(v['primary'] is not None for v in values),
            'comparison_valid':sum(v['comparison'] is not None for v in values),
            'primary_regex_disagreements':sum(v['primary'] is not None and v['primary']['authorized'] != v['regex'] for v in values),
            'comparison_regex_disagreements':sum(v['comparison'] is not None and v['comparison']['authorized'] != v['regex'] for v in values),
            'model_disagreements':sum(v['primary'] is not None and v['comparison'] is not None and v['primary']['authorized'] != v['comparison']['authorized'] for v in values)}

    def classify_intent(self, text: str) -> dict:
        if text not in self.intents:
            self.prepare_intents([{'request_text':text}])
        return self.intents[text]

    def review_plan(self, case: Row, tools: AuditTools, diagnostics: dict, steps: list[dict]) -> dict:
        from .reviewer import review_plan
        counted = _StageTools(tools)
        start = len(getattr(self.client, 'events', []))
        try:
            return review_plan(self, case, counted, diagnostics, steps)
        except (ProviderError, BudgetExceeded) as exc:
            result = self._unavailable(exc, counted.calls, case, 'reviewer')
            result.update(flags=[], handoff=[])
            events = getattr(self.client, 'events', [])[start:]
            result['execution'] = {'model_responses':sum(e.get('status') in {'cached','success'} for e in events),
                                   'http_attempts':sum(e.get('status')=='started' for e in events)}
            return result

    def case_complete(self, *args: Any, **kwargs: Any) -> dict:
        """Retry the failed completion, preserving tool history and all token caps."""
        attempt, waited = 0, 0
        wait_limit = getattr(self.client, 'cooldown_wait_seconds', 600)
        while attempt < 3:
            try:
                return self.client.complete(*args, **kwargs)
            except CooldownPending as exc:
                if self.config.cache_only or waited >= wait_limit:
                    raise ProviderError('Cooldown wait budget exhausted after '+str(waited)+' seconds') from None
                delay = min(max(0.05, exc.retry_at-self.client.now()), wait_limit-waited)
                self.client.event(role=args[0], status='cooldown_wait', wait_seconds=delay,
                                  retry_at=exc.retry_at, input_tokens=0, output_tokens=0)
                remaining = delay
                while remaining > 0:
                    chunk = min(30, remaining)
                    self.client.sleep(chunk)
                    remaining -= chunk
                waited += delay
                # Merely waiting consumes no HTTP retry or token reservation.
            except GenerationError:
                raise  # The controller has its own single format-only repair.
            except ProviderError:
                if self.config.cache_only or attempt == 2:
                    raise
                self.client.sleep(2 ** attempt)
                attempt += 1

    def _unavailable(self, exc, count, case=None, stage='agent'):
        print(f"WARNING: STAGE UNAVAILABLE: {(case or {}).get('case_id','unknown_case')} {stage}: {exc}", file=sys.stderr)
        return {'status':'unavailable', 'reason':str(exc), 'tool_calls':count, 'facts':[],
                'reason_type':'budget_exhausted' if isinstance(exc, BudgetExceeded) else 'cache_miss' if self.config.cache_only else 'provider_failure',
                'decision_preserved':True}

    def read_artifact(self, path: Path, manifest: Row, extracted_text: str) -> list[dict]:
        """One image request per PNG; PDFs use their clean text, without rendering."""
        image = path.suffix == '.png'
        metadata = {'file_id':manifest['file_id'],'captured_at':manifest['captured_at']}
        if image:
            content = [{'type':'text','text':json.dumps(metadata)},
                {'type':'image_url','image_url':{'url':'data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode()}}]
            prompt = self.prompt('media')
            checks=[extracted_text]
        else:
            prompt = self.prompt('document')
            content=json.dumps({**metadata,'text':extracted_text},ensure_ascii=False)
            checks=[extracted_text]
        try:
            response = self.client.complete('media',[{'role':'system','content':prompt},{'role':'user','content':content}],max_tokens=3000,
                                            response_schema=SCHEMAS['media'])
        except (ProviderError, BudgetExceeded) as exc:
            failure = self._unavailable(exc,0,{'case_id':manifest['file_id']},'media')
            return [{'page':1,'facts':[],'texts':checks,'finish_reason':'unavailable','invalid_shape':True,
                     'input_kind':'png' if image else 'pdf_text','provider_model':None,'pages':1,'failure':failure}]
        raw=response['choices'][0]['message'].get('content') or ''
        invalid=False
        rejected_shapes=0
        try:
            value=parse_json(raw)
            if set(value) != {'facts'} or not isinstance(value['facts'],list):
                raise ValueError('Invalid media response shape')
            from .semantic import normalize_candidate
            facts=[]
            for fact in value['facts']:
                fact=normalize_candidate(fact,extracted_text,image)
                if validate_shape(fact,SCHEMAS['media']['properties']['facts']['items']):
                    facts.append(fact)
                else:
                    rejected_shapes+=1
        except (ValueError,TypeError):
            facts=[];invalid=True
        return [{'page':1,'facts':facts,'texts':checks,'finish_reason':response['choices'][0].get('finish_reason'),
                 'invalid_shape':invalid or bool(rejected_shapes),'rejected_fact_shapes':rejected_shapes,'input_kind':'png' if image else 'pdf_text',
                 'provider_model':response.get('model'),'pages':1 if image else len([p for p in extracted_text.split('\f') if p.strip()])}]

    def investigate(self, case: Row, tools: AuditTools, diagnostics: dict, _scope_review: bool = False) -> dict:
        counted = _StageTools(tools)
        start = len(getattr(self.client, 'events', []))
        try:
            return self._investigate(case, counted, diagnostics, _scope_review)
        except (ProviderError, BudgetExceeded) as exc:
            return self._record_investigation_execution(self._unavailable(exc, counted.calls, case, 'investigator'), True, start)

    def _investigate(self, case, tools, diagnostics, _scope_review=False):
        from .alias_search import GAP_REASONS, alias_search
        reasons=set(diagnostics.get('investigation_reasons',[]))
        core=reasons-GAP_REASONS
        event_start=len(getattr(self.client,'events',[]))
        budget=max(0,min(6,self.config.max_tool_calls,getattr(tools,'dispatch_budget',6)))
        if not budget:
            return self._record_investigation_execution({'status':'case_tool_budget_exhausted','tool_calls':0,'facts':[]},False,event_start)
        if not reasons&GAP_REASONS:
            result=self._investigate_core(case,tools,diagnostics,_scope_review)
            return self._record_investigation_execution(result,True,event_start)
        # Preserve established semantic/intention prompts and their caches. Gap
        # retrieval never changes intent or consumes more than six total dispatches.
        result=self._investigate_core(case,tools,{**diagnostics,'investigation_reasons':sorted(core)},_scope_review) if core else {
            'status':'alias_only','tool_calls':0,'facts':[]}
        remaining=max(0,budget-result['tool_calls'])
        phase=alias_search(tools,diagnostics,self.client,self.config,min(3,remaining))
        result['facts']=result.get('facts',[])+phase['facts']
        result['tool_calls']+=phase['tool_calls']
        result['alias_search']={k:v for k,v in phase.items() if k!='facts'}
        return self._record_investigation_execution(result,bool(core),event_start)

    def _record_investigation_execution(self,result,core_ran,event_start):
        events=getattr(self.client,'events',[])[event_start:]
        alias=result.get('alias_search',{})
        responses=sum(e.get('status') in {'cached','success'} for e in events)
        result['execution']={'llm_investigator_ran':core_ran,
            'core_model_responses':responses-alias.get('model_responses',0),
            'all_model_responses':responses,'http_attempts':sum(e.get('status')=='started' for e in events)}
        return result

    def _investigation_messages(self, case, diagnostics, _scope_review):
        """Opening prompt for the investigator, plus any plan-reviewer handoff."""
        system = self.prompt('investigator')
        if _scope_review:
            system += '\n\n' + self.prompt('intent_review')
        messages = [{'role':'system','content':system}, {'role':'user','content':json.dumps({
            'case':case,'user_id':diagnostics.get('user_id'),'reasons':diagnostics.get('investigation_reasons',[]),
            'artifacts':diagnostics.get('artifact_only_evidence',[]),'intent':self.intents.get(case['request_text'])},ensure_ascii=False,sort_keys=True)}]
        if diagnostics.get('reviewer_handoff'):
            messages.append({'role':'user','content':json.dumps({'handoff_from':'plan_reviewer',
                'flags':diagnostics['reviewer_handoff'],
                'brief':diagnostics.get('reviewer_handoff_brief'),
                'task':'Investigate these flags with read-only tools; return new grounded facts only. Flags are leads, not facts.'},sort_keys=True)})
        return messages

    def _run_tool_calls(self, calls, count, tool_limit, tools, messages):
        """Answer exactly one tool result per call within the limit; returns the new dispatch count."""
        for call in calls:
            if count >= tool_limit:
                result = {'error':'Tool budget exhausted; return supported candidates now'}
            else:
                fn = call.get('function',{})
                try:
                    args = json.loads(fn.get('arguments','{}'))
                except (ValueError,TypeError):
                    args = None
                result = tools.dispatch(fn.get('name'),args)
                count += 1
            content = canonical_json(result)
            if len(content) > self.config.max_tool_chars:
                content = json.dumps({'truncated':True,'excerpt':content[:self.config.max_tool_chars]},ensure_ascii=False)
            messages.append({'role':'tool','tool_call_id':call['id'],'content':content})
        return count

    def _investigate_core(self, case, tools, diagnostics, _scope_review=False):
        messages = self._investigation_messages(case, diagnostics, _scope_review)
        count = 0
        reasons = set(diagnostics.get('investigation_reasons',[]))
        intent_only = bool(reasons) and reasons <= {'intent_disagreement','unclear_intent'}
        review_only = reasons == {'plan_review_flag'} and bool(diagnostics.get('reviewer_handoff_brief'))
        budget=max(0,min(6,self.config.max_tool_calls,getattr(tools,'dispatch_budget',6)))
        intent_reasons=reasons & {'intent_disagreement','unclear_intent'}
        intake=self.intents.get(case['request_text'],{})
        positive_intake=intake.get('regex') is True or (intake.get('primary') or {}).get('authorized') is True
        reserve_scope=bool(intent_reasons and positive_intake and not _scope_review and budget>=2)
        tool_limit = min(1 if intent_only else 3 if review_only else 6,budget-(1 if reserve_scope and not intent_only else 0))
        for round_no in range(7):
            schemas = tools.schemas()
            if intent_only:
                schemas = [s for s in schemas if s['function']['name'] == 'resolve_identity']
            choice = 'required' if round_no == 0 else ('none' if count >= tool_limit else 'auto')
            try:
                response = self.case_complete('investigator',messages,schemas if choice != 'none' else None,max_tokens=1500,
                    tool_choice=choice, response_schema=SCHEMAS['investigator'])
            except GenerationError:
                # One format-only recovery, without more tool dispatches. Facts
                # and intent remain unusable unless a tool was actually read.
                response=self.case_complete('investigator',messages,None,max_tokens=1500,response_schema=SCHEMAS['investigator'])
                choice='none'
            message = response['choices'][0]['message']
            calls = message.get('tool_calls') or []
            if not calls:
                if schemas and choice != 'none' and isinstance(self.client, ProviderClient):
                    response = self.case_complete('investigator',messages,None,max_tokens=1500,
                                                   response_schema=SCHEMAS['investigator'])
                    message = response['choices'][0]['message']
                try:
                    result = parse_json(message.get('content'))
                    if not validate_shape(result, SCHEMAS['investigator']):
                        raise ValueError('Invalid investigator shape')
                except (ValueError,TypeError):
                    return {'status':'invalid_json','tool_calls':count,'facts':[]}
                finished = {'status':'finished','tool_calls':count, 'facts':result.get('facts',[]) if count and isinstance(result.get('facts',[]),list) else [],
                        'intent':result.get('intent') if count else None, 'notes':str(result.get('notes',''))[:500]}
                proposal = finished.get('intent')
                intake = self.intents.get(case['request_text'],{})
                positive = intake.get('regex') is True or (intake.get('primary') or {}).get('authorized') is True
                if (not _scope_review and intent_reasons and budget >= 2 and positive
                        and (not isinstance(proposal,dict) or proposal.get('authorized') is not True)):
                    # Negative or unresolved reviews of positive intake require a
                    # focused scope check. Reuse the same read-only identity tool;
                    # both passes together dispatch at most two calls (under six).
                    focused={'user_id':diagnostics.get('user_id'),'investigation_reasons':sorted(intent_reasons)}
                    reviewed = self._investigate_core(case,tools,focused,_scope_review=True)
                    reviewed['facts']=finished['facts']+reviewed.get('facts',[])
                    reviewed['initial_intent'] = proposal
                    reviewed['scope_review'] = True
                    reviewed['tool_calls'] += count
                    return reviewed
                return finished
            # OpenAI protocol: preserve assistant call ids, then exactly one result per call.
            assistant,calls=tool_turn(message,round_no,'i')
            messages.append(assistant)
            count = self._run_tool_calls(calls, count, tool_limit, tools, messages)
        return {'status':'round_limit','tool_calls':count,'facts':[]}

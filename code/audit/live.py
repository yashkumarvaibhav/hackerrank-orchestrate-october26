"""Live semantic intake and bounded tool investigation; code owns all audit decisions."""
import base64
import hashlib
import json
import subprocess
from .providers import ProviderClient, parse_json, atomic_json
from .llm import fallback_intent
from .models import RESOURCE


class LiveLLM:
    def __init__(self, config):
        self.config = config
        self.client = ProviderClient(config)
        self.intents = {}
        self.artifact_diagnostics = []
        self.intent_diagnostics = []

    @property
    def stats(self):
        return self.client.stats

    def prompt(self, name):
        return (self.config.root / 'code' / 'prompts' / (name + '.md')).read_text()

    def prepare_intents(self, cases, batch_size=12):
        texts = sorted({c['request_text'] for c in cases})
        for start in range(0, len(texts), batch_size):
            batch = texts[start:start+batch_size]
            inputs = {hashlib.sha256(t.encode()).hexdigest()[:16]: t for t in batch}
            messages = [{'role':'system','content':self.prompt('intent')},
                        {'role':'user','content':json.dumps(inputs, ensure_ascii=False)}]
            results = {}
            for role in ['intent', 'comparison']:
                response = self.client.complete(role, messages, max_tokens=1300)
                try:
                    output = parse_json(response['choices'][0]['message'].get('content'))
                    items = output.get('items', [])
                    counts = {key: sum(isinstance(x,dict) and x.get('id') == key for x in items) for key in inputs}
                    accepted = {}
                    for item in items:
                        if not isinstance(item, dict):
                            continue
                        key = item.get('id'); authorized = item.get('authorized'); quote = item.get('quote')
                        if key in inputs and counts[key] == 1 and (type(authorized) is bool or authorized is None) and isinstance(quote,str) and quote and quote in inputs[key]:
                            accepted[key] = {'authorized':authorized, 'quote':quote}
                    results[role] = accepted
                except (ValueError, TypeError):
                    results[role] = {}
            for key, text in inputs.items():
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
    def intent_summary(self):
        values = list(self.intents.values())
        return {'unique_texts':len(values), 'flagged_texts':sum(v['disagreement'] for v in values),
            'primary_valid':sum(v['primary'] is not None for v in values),
            'comparison_valid':sum(v['comparison'] is not None for v in values),
            'primary_regex_disagreements':sum(v['primary'] is not None and v['primary']['authorized'] != v['regex'] for v in values),
            'comparison_regex_disagreements':sum(v['comparison'] is not None and v['comparison']['authorized'] != v['regex'] for v in values),
            'model_disagreements':sum(v['primary'] is not None and v['comparison'] is not None and v['primary']['authorized'] != v['comparison']['authorized'] for v in values)}

    def classify_intent(self, text):
        if text not in self.intents:
            self.prepare_intents([{'request_text':text}])
        return self.intents[text]

    def pages(self, path):
        if path.suffix == '.png':
            return [path]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        directory = self.config.cache_dir / 'rendered' / digest
        marker = directory / 'complete.json'
        if marker.exists():
            return [directory / name for name in json.loads(marker.read_text())]
        directory.mkdir(parents=True, exist_ok=True)
        subprocess.run(['pdftoppm', '-png', '-r', '110', str(path), str(directory/'page')],
                       check=True, capture_output=True, timeout=120)
        pages = sorted(directory.glob('page-*.png'), key=lambda p:int(p.stem.split('-')[-1]))
        if not pages:
            raise ValueError('No rendered PDF pages')
        marker.write_text(json.dumps([p.name for p in pages]))
        return pages

    def read_artifact(self, path, manifest, extracted_text):
        results = []
        for page_no, image in enumerate(self.pages(path), 1):
            digest = hashlib.sha256(image.read_bytes()).hexdigest()
            target = self.config.cache_dir / 'extracted' / (digest + '.txt')
            if target.exists():
                ocr = target.read_text()
            else:
                ocr = subprocess.run(['tesseract',str(image),'stdout'],check=True,capture_output=True,text=True,timeout=90).stdout
                target.parent.mkdir(parents=True,exist_ok=True); target.write_text(ocr)
            if path.suffix == '.pdf':
                page_text = subprocess.run(['pdftotext','-layout','-f',str(page_no),'-l',str(page_no),str(path),'-'],
                                          check=True,capture_output=True,text=True,timeout=90).stdout
                # Keep independent source strings; never allow a cross-source fabricated contiguous span.
                check_texts = [page_text, ocr]
            else:
                check_texts = [ocr]
            metadata = {'file_id':manifest['file_id'],'page':page_no,'captured_at':manifest['captured_at'],
                        'extracted_text':check_texts[0], 'allowed_resource_ids':sorted(set(RESOURCE.findall(' '.join(check_texts))))}
            messages = [{'role':'system','content':self.prompt('media')}, {'role':'user','content':[
                {'type':'text','text':json.dumps(metadata,ensure_ascii=False)},
                {'type':'image_url','image_url':{'url':'data:image/png;base64,'+base64.b64encode(image.read_bytes()).decode()}}]}]
            response = self.client.complete('media',messages,max_tokens=4000)
            raw = response['choices'][0]['message'].get('content') or ''
            invalid_shape = False
            try:
                decoded = json.loads(raw)
                output = {'facts':decoded} if isinstance(decoded,list) else parse_json(raw)
                if not isinstance(output.get('facts'),list):
                    invalid_shape = bool(output)
                    output = {'facts':[]}
            except (ValueError,TypeError):
                invalid_shape = True
                output = {'facts':[]}
            alt_path = target.with_suffix('.psm6.txt')
            if alt_path.exists():
                check_texts.append(alt_path.read_text())
            else:
                alt = subprocess.run(['tesseract',str(image),'stdout','--psm','6'],check=True,capture_output=True,text=True,timeout=90).stdout
                alt_path.write_text(alt); check_texts.append(alt)
            results.append({'page':page_no,'facts':output['facts'],'texts':check_texts,
                            'finish_reason':response['choices'][0].get('finish_reason'),'invalid_shape':invalid_shape})
        return results

    def investigate(self, case, tools, diagnostics, _scope_review=False):
        system = self.prompt('investigator')
        if _scope_review:
            system += '\n\n' + self.prompt('intent_review')
        messages = [{'role':'system','content':system}, {'role':'user','content':json.dumps({
            'case':case,'user_id':diagnostics.get('user_id'),'reasons':diagnostics.get('investigation_reasons',[]),
            'artifacts':diagnostics.get('artifact_only_evidence',[]),'intent':self.intents.get(case['request_text'])},ensure_ascii=False)}]
        count = 0
        reasons = set(diagnostics.get('investigation_reasons',[]))
        intent_only = bool(reasons) and reasons <= {'intent_disagreement','unclear_intent'}
        tool_limit = 1 if intent_only else min(6,self.config.max_tool_calls)
        for round_no in range(7):
            schemas = tools.schemas()
            if intent_only:
                schemas = [s for s in schemas if s['function']['name'] == 'resolve_identity']
            response = self.client.complete('investigator',messages,schemas,max_tokens=1500,
                tool_choice='required' if round_no == 0 else ('none' if count >= tool_limit else 'auto'))
            message = response['choices'][0]['message']
            calls = message.get('tool_calls') or []
            if not calls:
                try:
                    result = parse_json(message.get('content'))
                except (ValueError,TypeError):
                    return {'status':'invalid_json','tool_calls':count,'facts':[]}
                finished = {'status':'finished','tool_calls':count, 'facts':result.get('facts',[]) if count and isinstance(result.get('facts',[]),list) else [],
                        'intent':result.get('intent') if count else None, 'notes':str(result.get('notes',''))[:500]}
                proposal = finished.get('intent')
                intake = self.intents.get(case['request_text'],{})
                positive = intake.get('regex') is True or (intake.get('primary') or {}).get('authorized') is True
                if (not _scope_review and intent_only and self.config.max_tool_calls >= 2 and isinstance(proposal,dict)
                        and proposal.get('authorized') is False and positive):
                    # A negative review that overturns explicit intake requires a
                    # focused scope check. Reuse the same read-only identity tool;
                    # both passes together dispatch at most two calls (under six).
                    reviewed = self.investigate(case,tools,diagnostics,_scope_review=True)
                    reviewed['initial_intent'] = proposal
                    reviewed['scope_review'] = True
                    reviewed['tool_calls'] += count
                    return reviewed
                return finished
            # OpenAI protocol: preserve assistant call ids, then exactly one result per call.
            messages.append({k:message[k] for k in ['role','content','tool_calls'] if k in message})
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
                content = json.dumps(result,ensure_ascii=False)
                if len(content) > self.config.max_tool_chars:
                    content = json.dumps({'truncated':True,'excerpt':content[:self.config.max_tool_chars]},ensure_ascii=False)
                messages.append({'role':'tool','tool_call_id':call['id'],'content':content})
        return {'status':'round_limit','tool_calls':count,'facts':[]}

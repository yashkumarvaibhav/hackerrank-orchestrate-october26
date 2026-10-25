"""Ground model candidates in participant identifiers, OCR or clean document text."""
from __future__ import annotations
from typing import Any, TYPE_CHECKING

import re
from datetime import datetime, timezone
from .models import tokens, RESOURCE, USER, EMAIL, PHONE, HASH, timestamp

if TYPE_CHECKING:
    from .identity import IdentityIndex
    from .models import Row

CATEGORIES = {'USER_PROFILE','SECONDARY_IDENTIFIER','SEARCH_INDEX_ENTRY','CACHE_ENTRY','SUPPORT_MESSAGE',
    'SUPPORT_ATTACHMENT','ANALYTICS_PROFILE','PRODUCT_TELEMETRY','USER_EXPORT','MARKETING_PROFILE',
    'EMAIL_DELIVERY_LOG','SECURITY_AUDIT_LOG','LEGAL_HOLD_RECORD','BACKUP_ARCHIVE','ACCOUNT_TOMBSTONE','DATA_FLOW'}
COMPATIBLE = {
    'account': {'USER_PROFILE'}, 'search': {'SEARCH_INDEX_ENTRY','SECONDARY_IDENTIFIER'},
    'analytics': {'ANALYTICS_PROFILE','PRODUCT_TELEMETRY'}, 'support': {'SUPPORT_MESSAGE','SUPPORT_ATTACHMENT'},
    'data_flow': {'DATA_FLOW'}, 'backup': {'BACKUP_ARCHIVE'}, 'export': {'USER_EXPORT'},
    'audit_record': {'SECURITY_AUDIT_LOG'}, 'tombstone': {'ACCOUNT_TOMBSTONE'},
    'marketing': {'MARKETING_PROFILE'}, 'object': {'SUPPORT_ATTACHMENT'},
    'delivery_log': {'EMAIL_DELIVERY_LOG'}, 'telemetry': {'PRODUCT_TELEMETRY'},
    'legal_hold': {'LEGAL_HOLD_RECORD'}, 'cache': {'CACHE_ENTRY'},
}


def normalized(text: Any) -> str:
    return re.sub(r'\s+', ' ', str(text)).strip().casefold()


def source_span(span: Any, text: str) -> bool:
    if not isinstance(span,str) or not 3 <= len(span) <= 5000:
        return False
    if normalized(span) in normalized(text):
        return True
    def lexical(value):
        value = re.sub(r'\+\d[\d ()-]{7,}\d',lambda m:'phone'+re.sub(r'\D','',m.group()),normalized(value))
        labels = {'email','phone','detail','record','subject','reference','display','name','customer','score','last','indexed','id','_id','aid'}
        return [w for w in re.findall(r'[\w@.+-]+',value) if w not in labels]
    words, source = lexical(span), lexical(text)
    if len(words) < 3:
        return False
    for start,word in enumerate(source):
        if word != words[0]:
            continue
        n = 0
        for item in source[start:start+len(words)+60]:
            if item == words[n]:
                n += 1
                if n == len(words):
                    return True
    return False


def edit_distance_within(left: str, right: str, limit: int = 1) -> bool:
    """Bounded Levenshtein; substitutions/insertions/deletions, no phonetic guesses."""
    if abs(len(left)-len(right)) > limit:
        return False
    previous = list(range(len(right)+1))
    for i,a in enumerate(left,1):
        current = [i]
        for j,b in enumerate(right,1):
            current.append(min(current[-1]+1,previous[j]+1,previous[j-1]+(a!=b)))
        if min(current) > limit:
            return False
        previous = current
    return previous[-1] <= limit


def ocr_near(value: str, text: str, limit: int = 1) -> bool:
    needle = normalized(value)
    candidates = re.findall(r'[\w@.+-]+',normalized(text))
    # Missing spaces/underscores and common single-character OCR errors are bounded.
    return any(edit_distance_within(needle,candidate,limit) for candidate in candidates
               if len(candidate) >= 5 and abs(len(candidate)-len(needle)) <= limit)


def artifact_context(fact: Any, document_text: str) -> Any:
    if not isinstance(fact,dict):
        return fact
    rid = fact.get('resource_id','')
    if (fact.get('category') == 'SUPPORT_MESSAGE' and rid.startswith('support_')
            and set(RESOURCE.findall(document_text)) == {rid}
            and re.search(r'attachment properties',document_text,re.I)
            and re.search(r'uploader\s+customer',document_text,re.I)):
        return {**fact,'category':'SUPPORT_ATTACHMENT','kind':'observation','state':'PRESENT'}
    return fact


def normalize_candidate(fact: Any, text: str, image: bool = False) -> Any:
    """Normalize shape and downgrade unsupported claims; never manufacture an ID."""
    if not isinstance(fact,dict):return fact
    fact=dict(fact)
    if isinstance(fact.get('identifiers'),dict):
        fact['identifiers']=[value for value in fact['identifiers'].values() if isinstance(value,str)]
    # The array is advisory: recover exact typed identifiers already quoted in
    # the local span. Source/OCR pair validation still independently proves them;
    # no catalog value or neighboring panel supplies a missing identifier.
    span=fact.get('visible_text_span')
    if isinstance(span,str) and isinstance(fact.get('identifiers'),list):
        identifiers=list(fact['identifiers'])
        for pattern in (EMAIL,USER,PHONE,HASH):
            for match in pattern.finditer(span):
                if match.group() not in identifiers: identifiers.append(match.group())
        fact['identifiers']=identifiers
    if fact.get('category') in {'RETENTION_CONTEXT','BUSINESS_CONTEXT'}:
        fact.update(kind='context',reference_id=fact.get('reference_id') or fact.get('resource_id',''),resource_id='')
    elif re.fullmatch(r'user_\d+',str(fact.get('resource_id',''))) and fact.get('reference_id'):
        fact.update(kind='context',category='BUSINESS_CONTEXT',resource_id='')
    if fact.get('category') in {'DATA_FLOW','BACKUP_ARCHIVE'} and fact.get('state') in {'PRESENT','UNKNOWN'}:
        fact.update(kind='ownership',state='UNKNOWN')
    elif fact.get('state')=='ACTIVE' and fact.get('category') not in {'DATA_FLOW','BACKUP_ARCHIVE'}:
        fact['state']='PRESENT'
    if (not image and fact.get('category')=='SECURITY_AUDIT_LOG'
            and set(RESOURCE.findall(text))=={fact.get('resource_id')}
            and re.search(r'journal entry|signed record extract',text,re.I)):
        fact.update(kind='observation',state='PRESENT')
    for key in ['observed_at','retention_until']:
        if isinstance(fact.get(key),str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}',fact[key]):
            fact[key]+='T00:00:00Z'
    return artifact_context(fact,text)


def grounded_date(value: Any, span: str, label: str | None = None) -> bool:
    """Compare ISO or human-readable source dates, including split PDF time cells."""
    try:
        target = timestamp(value)
    except (ValueError,TypeError,AttributeError):
        return False
    if str(value) in span:
        return True
    scope = span
    if label:
        match = re.search(label,span,re.I)
        if not match:
            return False
        scope = span[match.end():match.end()+90]
    patterns = [r'(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})(?:\s+(\d{1,2})\s*[: ]\s*(\d{2})\s+UTC)?']
    for match in re.finditer(patterns[0],scope,re.I):
        day,month,year,hour,minute=match.groups()
        for fmt in ['%d %b %Y %H %M','%d %B %Y %H %M']:
            try:
                date = datetime.strptime(f'{day} {month} {year} {hour or "00"} {minute or "00"}',fmt).replace(tzinfo=timezone.utc)
                if date == target:
                    return True
            except ValueError:
                pass
    return False


def image_identifier_grounded(value: Any, scope: str) -> bool:
    if tokens(value) and tokens(value) <= tokens(scope):
        return True
    if USER.fullmatch(str(value)):
        # A different valid user ID is another subject, not a correctable OCR typo.
        return any(not USER.fullmatch(word) and edit_distance_within(str(value),word,1)
                   for word in re.findall(r'[\w@.+-]+',scope))
    return ocr_near(value,scope)


def image_resource_windows(text: str, resource_id: str, known_resources: set[str] | None = None) -> list[str]:
    """Local OCR panels, bounded by another resource row; catalogs are not pixels."""
    lines = [line for line in text.splitlines() if line.strip()] or [text]
    windows = []
    for i, line in enumerate(lines):
        candidates = re.findall(r'[\w@.+-]+',normalized(line))
        matched = any(word == resource_id or (not RESOURCE.fullmatch(word) and edit_distance_within(resource_id,word,1)) for word in candidates)
        if not matched and resource_id in (known_resources or set()):
            for word in candidates:
                if RESOURCE.fullmatch(word) or not edit_distance_within(resource_id,word,2):continue
                matches={rid for rid in known_resources if abs(len(rid)-len(word))<=2 and edit_distance_within(rid,word,2)}
                if matches == {resource_id}:
                    matched=True
                    break
        if not matched:continue
        start, end = i, i+1
        boundary = re.compile(RESOURCE.pattern.replace(r'_\d+', r'[_.]\d+'))
        while start > max(0,i-12) and not boundary.search(lines[start-1]):
            start -= 1
        while end < min(len(lines),i+13) and not boundary.search(lines[end]):
            end += 1
        windows.append('\n'.join(lines[start:end])[:1800])
    return windows


def _ground_resource(fact, kind, category, rid, span, text, image, known_resources):
    """Ground the resource (or a context reference) in the source; returns (windows, grounding, reason)."""
    grounding = {}
    windows = [text] if image and kind == "context" else []
    if kind=='context':
        reference = fact.get('reference_id','')
        if not isinstance(reference,str) or len(reference)<4 or not source_span(reference,text):
            return windows,grounding,'context_reference_not_grounded'
    else:
        if not isinstance(rid,str) or not RESOURCE.fullmatch(rid) or (not image and rid not in span):
            return windows,grounding,'resource_not_in_span'
        if category not in COMPATIBLE.get(rid.rsplit('_',1)[0],set()):
            return windows,grounding,'category_system_mismatch'
        if image:
            windows = image_resource_windows(text,rid,known_resources)
            if not windows or not ocr_near(rid,span):
                return windows,grounding,'resource_not_grounded'
            grounding['resource']='ocr_exact_or_unique_fuzzy'
        elif rid not in text:
            return windows,grounding,'resource_not_in_span'
    return windows,grounding,None


def _ground_subjects(identifiers, span, text, image, windows, known, identity, row):
    """Map quoted identifiers to participant subjects; returns (subjects, discarded, reason)."""
    subjects=set()
    if image:
        # A single-subject screen (profile, ticket or subject-filtered log) can
        # tie several resources to its one subject even across OCR table columns.
        visible=tokens(text)
        for uid in identity.owners(tokens(span) | set().union(*(tokens(v) for v in identifiers))):
            owner_aliases=identity.aliases(uid,row['captured_at'],'relaxed')
            if visible and all(token in owner_aliases or (not token.startswith('user:') and any(
                    token.split(':',1)[0]==alias.split(':',1)[0] and edit_distance_within(token.split(':',1)[1],alias.split(':',1)[1],1)
                    for alias in owner_aliases)) for token in visible):
                windows.append(text)
                break
    discarded=0
    for value in identifiers:
        if not isinstance(value,str) or (not image and normalized(value) not in normalized(span) and not (tokens(value) and tokens(value)<=tokens(span))):
            return subjects,discarded,'identifier_not_in_span'
        values=tokens(value)
        # Order IDs and other business references belong in reference_id, not subjects.
        if not values:
            continue
        if image and not any(image_identifier_grounded(value,window) for window in windows):
            discarded += 1
            continue
        if values <= known:
            subjects |= values
        elif image:
            # A corrected identity must map uniquely to the participant directory and
            # be within one character of OCR. Fuzzy OCR never creates a new person.
            candidates={token for token in known if token.split(':',1)[0] in {'email','user'}
                and ocr_near(value,text) and edit_distance_within(token.split(':',1)[1],value.lower(),1)}
            if len(candidates)==1:
                subjects |= candidates
            elif values<=tokens(text) or ocr_near(value,text):
                # Grounded business identifiers may belong to a decoy absent from
                # the participant directory. Keep them unresolved, never relabel.
                subjects |= values
            else:
                discarded+=1
        else:
            return subjects,discarded,'identity_not_indexed'
    return subjects,discarded,None


def _image_subjects_paired(subjects, windows, known, identity):
    """True when some OCR panel shows every subject beside only one known person."""
    for window in windows:
        if all(subject in tokens(window) or image_identifier_grounded(subject.split(':',1)[1],window) for subject in subjects):
            # A panel mentioning another known person cannot transfer ownership.
            visible = tokens(window)&known
            if len(identity.owners(visible | subjects)) <= 1:
                return True
    return False


def _observation_reason(fact, category, state, span, data):
    """Check an observed state against its quoted span; returns a rejection reason or None."""
    s=normalized(span)
    if category=='DATA_FLOW' and state not in {'ACTIVE','DISABLED','UNKNOWN'}:
        return 'flow_requires_process_state'
    if category=='BACKUP_ARCHIVE' and state not in {'ACTIVE','BLOCKED','UNKNOWN'}:
        return 'backup_requires_restore_state'
    if state=='PRESENT':
        if re.search(r'\b(?:not found|not_found|rows\s*[=:]\s*0|absent|404)\b',s):
            return 'contradictory_presence'
    elif state=='ABSENT':
        if not re.search(r'\b(?:404|not found|not_found|rows\s*[=:]\s*0|absent)\b',s):
            return 'absence_not_supported'
    elif state in {'ACTIVE','DISABLED','BLOCKED'}:
        patterns={
            'ACTIVE':r'\b(?:active|enabled\s*[=:]\s*true|restore_allowed\s*[=:]\s*true|running|allowed|eligible|healthy|continuous(?: sync)?)\b',
            'DISABLED':r'\b(?:disabled|inactive|enabled\s*[=:]\s*false|stopped|paused)\b',
            'BLOCKED':r'\b(?:blocked|denied|restore_allowed\s*[=:]\s*false|decision\s*[=:]\s*deny)\b'}
        if not re.search(patterns[state],s) or re.search(r'\b(?:not|never|no longer) (?:active|enabled|running|allowed|eligible|blocked|disabled)\b',s):
            return 'process_state_not_supported'
    elif state in {'ANONYMIZED','REDACTED'}:
        required={'email','phone','email_hash','name'} if category in {'SUPPORT_MESSAGE','ACCOUNT_TOMBSTONE','EMAIL_DELIVERY_LOG'} else {'email','phone','email_hash','customer_reference'}
        fields=fact.get('fields',{})
        if not isinstance(fields,dict) or not required<=set(fields) or any(fields[k] not in {None,'','[REDACTED]'} for k in required):
            return 'compliant_state_needs_structured_field_proof'
        if any(not re.search(re.escape(k)+r'\s*[:=|]?\s*(?:null|none|\[redacted\]|-)(?:\b|$)',s) for k in required):
            return 'compliant_fields_not_in_span'
        from .state import identifier_exposed
        if identifier_exposed(fields, linking=state=='ANONYMIZED'):
            return 'compliant_state_exposes_identifier'
        data.update(fields)
    elif state!='UNKNOWN':
        return 'unknown_state'
    else:
        return 'unknown_observation_state'
    if category=='SUPPORT_ATTACHMENT':
        if not re.search(r'attachment|delivery.{0,15}correction|uploaded file',s):
            return 'attachment_category_not_supported'
        data['subject_only']=True
    if category=='SECURITY_AUDIT_LOG' and not re.search(r'audit|journal|security',s):
        return 'security_category_not_supported'
    return None


def _retention_reason(fact, kind, category, rid, text, span, image, data):
    """Keep a retention date only when the source literally states it; returns a reason or None."""
    value=fact['retention_until']
    date_source = text if not image and set(RESOURCE.findall(text))=={rid} else span
    if not grounded_date(value,date_source,r'retain(?:ed)?[ -]until|retention[ _]until'):
        if kind=='ownership' or category not in {'SECURITY_AUDIT_LOG','LEGAL_HOLD_RECORD','RETENTION_CONTEXT'}:
            data['unverified_date_discarded']=True
        else:
            return 'retention_not_source_grounded'
    else:
        data['retention_until']=value
    return None


def validated_fact(fact: Any, text: str, row: Row, identity: IdentityIndex, cutoff: str | None = None,
                   aliases: set[str] | None = None, ownership_mode: str = 'strict',
                   known_resources: set[str] | None = None) -> tuple[dict | None, str | None]:
    """Return (accepted fact, None) or (None, rejection reason); code, not the model, decides."""
    if not isinstance(fact,dict):
        return None,'not_object'
    span = fact.get('visible_text_span','')
    if not isinstance(span,str) or not 3 <= len(span) <= 5000:
        return None,'missing_visible_span'
    image = row.get('file_path','').lower().endswith('.png')
    if not image and not source_span(span,text):
        return None,'span_not_in_extraction'
    kind = fact.get('kind')
    if kind not in {'observation','ownership','context'}:
        return None,'unknown_kind'
    category = fact.get('category')
    if category not in CATEGORIES and not (kind=='context' and category in {'RETENTION_CONTEXT','BUSINESS_CONTEXT'}):
        return None,'unknown_category'
    rid = fact.get('resource_id','')
    windows, grounding, reason = _ground_resource(fact, kind, category, rid, span, text, image, known_resources)
    if reason:
        return None,reason
    identifiers = fact.get('identifiers',[])
    if not isinstance(identifiers,list):
        return None,'invalid_identifiers'
    known = set().union(*(identity.aliases(uid,row['captured_at'],'relaxed') for uid in identity.identities))
    subjects, discarded, reason = _ground_subjects(identifiers, span, text, image, windows, known, identity, row)
    if reason:
        return None,reason
    state=fact.get('state','UNKNOWN')
    unlinked_compliant = not image and not identifiers and state in {'REDACTED','ANONYMIZED'} and rid in (known_resources or set())
    if not subjects and not unlinked_compliant:
        return None,'no_identifiers'
    if not image and not subjects <= tokens(text):
        return None,'identity_not_indexed'
    if not image:
        subjects |= tokens(span)&known
    elif not _image_subjects_paired(subjects, windows, known, identity):
        return None,'image_subject_resource_not_paired'
    owners=identity.owners(subjects)
    if len(owners)>1:
        return None,'multiple_subjects_in_span'
    if aliases is not None and subjects and not subjects&aliases:
        return None,'different_subject'
    grounding['identity']=('ocr_unresolved' if subjects-known else 'participant_index') if subjects else 'independent_resource_ownership_required'
    at=row['captured_at']
    if fact.get('observed_at') and fact['observed_at']!=row['captured_at']:
        if not grounded_date(fact['observed_at'],span):
            return None,'date_not_literal'
        at=fact['observed_at']
    if cutoff and (timestamp(at)>timestamp(cutoff) or timestamp(row['captured_at'])>timestamp(cutoff)):
        if kind!='ownership' or ownership_mode!='relaxed':
            return None,'future_state'
    data={'resource_id':rid,'semantic_span':span,'grounding':grounding,'discarded_identifier_count':discarded}
    if kind=='observation':
        reason=_observation_reason(fact, category, state, span, data)
        if reason:
            return None,reason
    if fact.get('retention_until'):
        reason=_retention_reason(fact, kind, category, rid, text, span, image, data)
        if reason:
            return None,reason
    return {'kind':kind,'resource_id':rid,'reference_id':fact.get('reference_id',''),'category':category,'state':state,
            'subjects':subjects,'observed_at':at,'data':data},None

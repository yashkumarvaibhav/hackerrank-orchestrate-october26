"""Validate candidate facts against independent extraction and known identities."""
import re
from datetime import datetime, timezone
from .models import tokens, RESOURCE, timestamp

CATEGORIES = {'USER_PROFILE','SECONDARY_IDENTIFIER','SEARCH_INDEX_ENTRY','CACHE_ENTRY','SUPPORT_MESSAGE',
    'SUPPORT_ATTACHMENT','ANALYTICS_PROFILE','PRODUCT_TELEMETRY','USER_EXPORT','MARKETING_PROFILE',
    'EMAIL_DELIVERY_LOG','SECURITY_AUDIT_LOG','LEGAL_HOLD_RECORD','BACKUP_ARCHIVE','ACCOUNT_TOMBSTONE','DATA_FLOW'}


def normalized(text):
    return re.sub(r'\s+', ' ', str(text)).strip().casefold()


def source_span(span, text):
    if not isinstance(span,str) or not 3 <= len(span) <= 5000:
        return False
    if normalized(span) in normalized(text):
        return True
    # OCR may insert field labels between adjacent visible values. Require the same
    # ordered lexical tokens in a bounded local window, with no missing fact tokens.
    def lexical(value):
        value = re.sub(r'\+\d[\d ()-]{7,}\d',lambda m:'phone'+re.sub(r'\D','',m.group()),normalized(value))
        # Column labels can occur above an entire row in OCR and beside each field
        # in vision. Identity and resource values still need independent exact matches.
        labels = {'email','phone','detail','record','subject','reference','display','name','customer','score','last','indexed','id','_id','aid'}
        return [w for w in re.findall(r'[\w@.+-]+',value) if w not in labels]
    words = lexical(span)
    source = lexical(text)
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


def artifact_context(fact, document_text):
    """A customer-uploaded, single-resource attachment has a document-level type.

    PDF page one may contain the subject and page two the file properties. Neither
    page alone is a shared support conversation; both belong to the same file ID.
    """
    if not isinstance(fact,dict):
        return fact
    rid = fact.get('resource_id','')
    if (fact.get('category') == 'SUPPORT_MESSAGE' and rid.startswith('support_')
            and set(RESOURCE.findall(document_text)) == {rid}
            and re.search(r'attachment properties',document_text,re.I)
            and re.search(r'uploader\s+customer',document_text,re.I)):
        return {**fact,'category':'SUPPORT_ATTACHMENT'}
    return fact


def validated_fact(fact, text, row, identity, cutoff=None, aliases=None, ownership_mode='strict'):
    """Fail closed. No model-selected citation/system/cutoff can override source metadata."""
    if not isinstance(fact, dict):
        return None, 'not_object'
    span = fact.get('visible_text_span', '')
    if not source_span(span, text):
        return None, 'span_not_in_extraction'
    rid = fact.get('resource_id', '')
    if not isinstance(rid, str) or not RESOURCE.fullmatch(rid) or rid not in span or rid not in text:
        return None, 'resource_not_in_span'
    category = fact.get('category')
    if category not in CATEGORIES:
        return None, 'unknown_category'
    compatible = {
        'account': {'USER_PROFILE'}, 'search': {'SEARCH_INDEX_ENTRY','SECONDARY_IDENTIFIER'},
        'analytics': {'ANALYTICS_PROFILE','PRODUCT_TELEMETRY'}, 'support': {'SUPPORT_MESSAGE','SUPPORT_ATTACHMENT'},
        'data_flow': {'DATA_FLOW'}, 'backup': {'BACKUP_ARCHIVE'}, 'export': {'USER_EXPORT'},
        'audit_record': {'SECURITY_AUDIT_LOG'}, 'tombstone': {'ACCOUNT_TOMBSTONE'},
        'marketing': {'MARKETING_PROFILE'}, 'object': {'SUPPORT_ATTACHMENT'},
        'delivery_log': {'EMAIL_DELIVERY_LOG'}, 'telemetry': {'PRODUCT_TELEMETRY'},
        'legal_hold': {'LEGAL_HOLD_RECORD'}, 'cache': {'CACHE_ENTRY'},
    }
    if category not in compatible.get(rid.rsplit('_',1)[0],set()):
        return None, 'category_system_mismatch'
    kind = fact.get('kind')
    if kind not in {'observation', 'ownership'}:
        return None, 'unknown_kind'
    identifiers = fact.get('identifiers', [])
    if not isinstance(identifiers, list) or not identifiers:
        return None, 'no_identifiers'
    subjects = set()
    for value in identifiers:
        if not isinstance(value, str) or (normalized(value) not in normalized(span) and not (tokens(value) and tokens(value) <= tokens(span))):
            return None, 'identifier_not_in_span'
        subjects |= tokens(value)
    known = set().union(*(identity.aliases(uid, row['captured_at'], 'relaxed') for uid in identity.identities))
    if not subjects or subjects - known or not subjects <= tokens(text):
        return None, 'identity_not_indexed'
    # All visible identifiers are checked too; a model cannot hide a conflicting row.
    visible = tokens(span) & known
    subjects |= visible
    owners = identity.owners(subjects)
    if len(owners) != 1:
        return None, 'multiple_subjects_in_span'
    if aliases is not None and not subjects & aliases:
        return None, 'different_subject'
    at = row['captured_at']
    if fact.get('observed_at') and fact['observed_at'] != row['captured_at']:
        date_span = fact.get('date_span', '')
        if not source_span(date_span, span) or fact['observed_at'] != date_span:
            return None, 'date_not_literal'
        try:
            timestamp(date_span)
        except (ValueError, TypeError):
            return None, 'invalid_date'
        at = date_span
    if cutoff and (timestamp(at) > timestamp(cutoff) or timestamp(row['captured_at']) > timestamp(cutoff)):
        if kind != 'ownership' or ownership_mode != 'relaxed':
            return None, 'future_state'
    # Candidate state must be supported by independent primitive content, not a verdict.
    s = normalized(span)
    state = fact.get('state', 'UNKNOWN')
    data = {'resource_id': rid, 'semantic_span': span}
    if category == 'DATA_FLOW' and state not in {'ACTIVE','DISABLED','UNKNOWN'}:
        return None, 'flow_requires_process_state'
    if category == 'BACKUP_ARCHIVE' and state not in {'ACTIVE','BLOCKED','UNKNOWN'}:
        return None, 'backup_requires_restore_state'
    if state == 'PRESENT':
        if re.search(r'\b(?:not found|not_found|rows\s*[=:]\s*0|absent|404)\b', s):
            return None, 'contradictory_presence'
        # Existing record identifier + direct identifiers or retained stable reference.
        if not subjects:
            return None, 'presence_not_supported'
    elif state == 'ABSENT':
        if not re.search(r'\b(?:404|not found|not_found|rows\s*[=:]\s*0|absent)\b', s):
            return None, 'absence_not_supported'
    elif state in {'ACTIVE', 'DISABLED', 'BLOCKED'}:
        patterns = {'ACTIVE': r'\b(?:active|enabled\s*[=:]\s*true|restore_allowed\s*[=:]\s*true|running)\b',
                    'DISABLED': r'\b(?:disabled|enabled\s*[=:]\s*false|stopped)\b',
                    'BLOCKED': r'\b(?:blocked|restore_allowed\s*[=:]\s*false|decision\s*[=:]\s*deny)\b'}
        if not re.search(patterns[state], s) or re.search(r'\b(?:not|never|no longer) (?:active|enabled|running|blocked|disabled)\b',s):
            return None, 'process_state_not_supported'
    elif state in {'ANONYMIZED', 'REDACTED'}:
        # A semantic claim alone cannot prove removal of all required fields.
        return None, 'compliant_state_needs_structured_field_proof'
    elif state != 'UNKNOWN':
        return None, 'unknown_state'
    elif kind == 'observation':
        return None, 'unknown_observation_state'
    if category == 'SUPPORT_ATTACHMENT':
        if not re.search(r'attachment|delivery.{0,15}correction|uploaded file', s):
            return None, 'attachment_category_not_supported'
        data['subject_only'] = True
    if category == 'SECURITY_AUDIT_LOG' and not re.search(r'audit|journal|security', s):
        return None, 'security_category_not_supported'
    if fact.get('retention_until'):
        retention = fact.get('retention_span', '')
        value = fact['retention_until']
        try:
            target_date = timestamp(value)
        except (ValueError,TypeError):
            return None, 'invalid_retention'
        literal = source_span(retention, span) and retention == value
        # PDF table cells often split HH:MM into two columns. Parse the source's
        # labeled English date independently; do not trust a model's reformatted span.
        natural = re.search(r'retain(?:ed)? until\s+(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\s+(\d{1,2})\s*[: ]\s*(\d{2})\s+UTC',span,re.I)
        parsed = None
        if natural:
            for fmt in ['%d %b %Y %H %M','%d %B %Y %H %M']:
                try:
                    parsed = datetime.strptime(' '.join(natural.groups()),fmt).replace(tzinfo=timezone.utc)
                    break
                except ValueError:
                    pass
        if not literal and parsed != target_date:
            return None, 'retention_not_source_grounded'
        data['retention_until'] = value
    return {'kind': kind, 'resource_id': rid, 'category': category, 'state': state,
            'subjects': subjects, 'observed_at': at, 'data': data}, None

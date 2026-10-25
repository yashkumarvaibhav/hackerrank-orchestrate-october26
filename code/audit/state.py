"""Observation interpretation and cutoff-safe reconstruction, separate from ownership."""
from __future__ import annotations
from typing import Any, Iterable, TYPE_CHECKING

from dataclasses import replace
import json
from .models import tokens, timestamp

if TYPE_CHECKING:
    from .evidence_index import EvidenceIndex
    from .models import Observation


def yes(value: Any) -> bool:
    return str(value).lower() in {"true", "1", "yes", "allow", "allowed"}


# Deliberately explicit: operational *_name keys are not personal identifiers.
DIRECT_IDENTIFIER_FIELDS = frozenset({
    "name", "full_name", "first_name", "last_name", "given_name", "family_name", "display_name", "username",
    "email", "email_address", "email_hash", "hashed_email", "phone", "phone_number", "mobile_number",
    "user_name", "user_email", "user_phone", "user_email_hash",
    "customer_name", "customer_email", "customer_phone", "customer_email_hash",
    "subject_name", "subject_email", "subject_phone", "subject_email_hash",
    "requester_name", "requester_email", "requester_phone", "requester_email_hash",
    "recipient_name", "recipient_email", "recipient_phone", "recipient_email_hash",
    "contact_name", "contact_email", "contact_phone", "contact_email_hash",
})
LINKING_IDENTIFIER_FIELDS = frozenset({
    "user_id", "user_reference", "user_ref", "user_key", "user_hash", "hashed_user_id", "linked_user_id",
    "subject_id", "subject_reference", "subject_ref", "subject_key", "subject_hash", "subject_user_id",
    "customer_id", "customer_reference", "customer_ref", "customer_key", "customer_hash",
    "account_id", "account_reference", "account_ref", "account_key", "account_hash",
    "profile_id", "profile_reference", "profile_ref", "profile_key", "profile_hash", "profile_user_id",
    "requester_id", "requester_reference", "requester_ref", "requester_key", "requester_hash", "requester_user_id",
    "contact_id", "contact_reference", "contact_ref", "contact_key", "contact_hash",
})
CLEARED_IDENTIFIERS = {'', 'null', 'none', '[redacted]', '[anonymized]', 'no direct identifier', 'no direct identifiers'}


def exposed_identifier_fields(data: dict, linking: bool = False) -> list[str]:
    """Report field paths, never identifier values, including nested record content."""
    fields = DIRECT_IDENTIFIER_FIELDS | LINKING_IDENTIFIER_FIELDS if linking else DIRECT_IDENTIFIER_FIELDS
    prohibited = ('email:', 'phone:', 'hash:', 'user:') if linking else ('email:', 'phone:', 'hash:')
    exposed = []
    for key, value in data.items():
        if isinstance(value, dict):
            exposed.extend(key + '.' + path for path in exposed_identifier_fields(value, linking))
        elif isinstance(value, list):
            for i, item in enumerate(value):
                if isinstance(item, dict):
                    exposed.extend(f'{key}[{i}].' + path for path in exposed_identifier_fields(item, linking))
                elif isinstance(item, str) and any(t.startswith(prohibited) for t in tokens(item)):
                    exposed.append(f'{key}[{i}]')
        empty = value is None or (isinstance(value, str) and value.strip().lower() in CLEARED_IDENTIFIERS)
        if not empty and key in fields:
            exposed.append(key)
        if isinstance(value, str) and key not in {'semantic_span', 'location'}:
            if any(t.startswith(prohibited) for t in tokens(value)):
                exposed.append(key)
    return sorted(set(exposed))


def identifier_exposed(data: dict, linking: bool = False) -> bool:
    return bool(exposed_identifier_fields(data, linking))


def infer_state(category: str, data: dict) -> str:
    explicit = str(data.get("result", "")).upper()
    if explicit in {"NOT_FOUND", "ABSENT"}:
        return "ABSENT"
    if explicit in {"ACTIVE", "DISABLED", "BLOCKED"}:
        return explicit
    if explicit in {"FOUND", "IDENTIFIABLE", "PRESENT"}:
        return "PRESENT"
    event = data.get("event", "")
    if category == "DATA_FLOW":
        if "enabled" not in data:
            return "UNKNOWN"
        return "ACTIVE" if yes(data["enabled"]) or yes(data.get("scheduler_registered", False)) else "DISABLED"
    if category == "BACKUP_ARCHIVE":
        if data.get("decision") == "deny" or yes(data.get("deletion_block", False)):
            return "BLOCKED"
        if "restore_allowed" in data:
            return "ACTIVE" if yes(data["restore_allowed"]) else "BLOCKED"
        if "eligible" in data:
            return "ACTIVE" if yes(data["eligible"]) else "BLOCKED"
        return "UNKNOWN"
    if str(data.get("rows")) == "0" or str(data.get("status_code", data.get("http_status"))) == "404":
        return "ABSENT"
    if category == "SEARCH_INDEX_ENTRY":
        if "hits" in data:
            return "PRESENT" if data["hits"] else "ABSENT"
        if data.get("result") == "miss":
            return "ABSENT"
        return "PRESENT"
    if category in {"ANALYTICS_PROFILE", "PRODUCT_TELEMETRY"}:
        if identifier_exposed(data, linking=True):
            return "PRESENT"
        if "direct_identifiers" in data:
            return "ANONYMIZED" if str(data["direct_identifiers"]) == "0" else "PRESENT"
        return "ANONYMIZED"
    if category in {"SUPPORT_MESSAGE", "ACCOUNT_TOMBSTONE", "EMAIL_DELIVERY_LOG"}:
        if identifier_exposed(data):
            return "PRESENT"
        if explicit == "REDACTED":
            return "REDACTED"
        if "pii_scan" in event:
            return "PRESENT"
        if data.get("message_text") == "[REDACTED]":
            return "REDACTED"
        prose = str(data.get("message_text", data.get("message_excerpt", "")))
        if any(t.startswith(("email:", "phone:", "hash:")) for t in tokens(prose)):
            return "PRESENT"
        fields = {k: data[k] for k in data if k in {
            "name", "full_name", "email", "phone", "email_hash", "requester_name", "requester_email", "requester_phone"}}
        if fields:
            return "REDACTED"
        # Identifier-bearing conversation prose is exposed; metadata user references may remain.
        return "UNKNOWN"
    return "PRESENT"


def reconstruct(index: EvidenceIndex, keys: Iterable[tuple[str, str]], cutoff: str,
                aliases: set[str] | None = None) -> tuple[list[Observation], list[str]]:
    """Latest observation per physical copy; a surviving replica prevents COMPLETE."""
    selected = []
    issues = []
    for key in sorted(keys):
        eligible = []
        for observation in index.by_resource.get(key,[]):
            if not observation.eligible(cutoff):continue
            if aliases and observation.subject_tokens and not observation.subject_tokens & aliases:
                issues.append('state_subject_mismatch:'+'/'.join(key))
                continue
            eligible.append(observation)
        # Full collection snapshots prove absence only within their declared scope.
        for scope in index.scopes:
            if scope["system"] != key[0] or timestamp(scope["captured_at"]) > timestamp(cutoff) or timestamp(scope.get("observed_at", scope["captured_at"])) > timestamp(cutoff):
                continue
            if scope.get("subject_tokens") is not None and not (scope["subject_tokens"] & (aliases or set())):
                continue
            categories = {o.category for o in index.by_resource.get(key, [])}
            # An explicit source_resource_id can identify an account absent from every
            # captured table. Its unambiguous service schema supplies the category.
            if not categories and key[0] == "account_service":
                categories = {"USER_PROFILE"}
            if scope["category"] not in categories or key[1] in scope["resource_ids"]:
                continue
            if scope["category"] not in {"USER_PROFILE", "SEARCH_INDEX_ENTRY", "SECONDARY_IDENTIFIER", "SUPPORT_ATTACHMENT", "USER_EXPORT", "MARKETING_PROFILE", "CACHE_ENTRY"}:
                continue
            from .models import Observation
            eligible.append(Observation(key[0], key[1], scope["category"], "ABSENT", scope["evidence_id"],
                scope.get("observed_at", scope["captured_at"]), scope["captured_at"], scope["location"], scope["copy"],
                {"absence_basis": "captured_complete_collection"}, quality=1))
        if not eligible:
            issues.append("state_unavailable:" + "/".join(key))
            continue
        latest = {}
        for observation in sorted(eligible, key=lambda o: (timestamp(o.observed_at), o.quality, o.evidence_id, o.location)):
            latest[observation.copy] = observation
        # Copies with unknown values remain explicitly uncertain.
        for observation in latest.values():
            if observation.state == "UNKNOWN":
                issues.append("state_unknown:" + "/".join(key))
        selected.extend(latest[copy] for copy in sorted(latest))
    return selected, issues

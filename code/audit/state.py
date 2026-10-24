"""Observation interpretation and cutoff-safe reconstruction, separate from ownership."""
from dataclasses import replace
import json
from .models import tokens, timestamp


def yes(value):
    return str(value).lower() in {"true", "1", "yes", "allow", "allowed"}


def infer_state(category, data):
    explicit = str(data.get("result", "")).upper()
    if explicit in {"NOT_FOUND", "ABSENT"}:
        return "ABSENT"
    if explicit in {"REDACTED", "ANONYMIZED", "ACTIVE", "DISABLED", "BLOCKED"}:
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
        if "direct_identifiers" in data:
            return "ANONYMIZED" if str(data["direct_identifiers"]) == "0" else "PRESENT"
        fields = {k: data.get(k) for k in ("user_id", "customer_reference", "subject_reference", "email", "phone", "email_hash")}
        return "PRESENT" if any(v not in {None, "", "null"} for v in fields.values()) else "ANONYMIZED"
    if category in {"SUPPORT_MESSAGE", "ACCOUNT_TOMBSTONE", "EMAIL_DELIVERY_LOG"}:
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
            return "PRESENT" if any(v not in {None, "", "null"} for v in fields.values()) else "REDACTED"
        # Identifier-bearing conversation prose is exposed; metadata user references may remain.
        return "UNKNOWN"
    return "PRESENT"


def reconstruct(index, keys, cutoff, aliases=None):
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
        selected.extend(latest.values())
    return selected, issues

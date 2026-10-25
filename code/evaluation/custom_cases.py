"""Synthetic regression scenarios, not participant case labels."""
from __future__ import annotations
from types import SimpleNamespace
from collections import defaultdict
from audit.models import Observation, Link
from audit.state import reconstruct, infer_state
from audit.llm import fallback_intent
from audit.evidence_index import EvidenceIndex


def run_custom_cases() -> list[dict]:
    results = []
    def record(name, description, passed):
        results.append({"name": name, "description": description, "passed": bool(passed)})
    cutoff = "2026-02-01T00:00:00Z"
    before = "2026-01-30T00:00:00Z"
    later = "2026-02-03T00:00:00Z"
    key = "account_service", "account_990001"
    old = Observation(*key, "USER_PROFILE", "PRESENT", "fixture_old", before, before, "fixture")
    new = Observation(*key, "USER_PROFILE", "ABSENT", "fixture_later", later, later, "fixture")
    index = SimpleNamespace(by_resource={key: [old, new]}, scopes=[])
    states, _ = reconstruct(index, {key}, cutoff)
    record("Later deletion cannot change earlier audit", "A present record before cutoff and an absent readback afterward must remain PRESENT at the earlier audit.", len(states) == 1 and states[0].state == "PRESENT" and states[0].evidence_id == "fixture_old")
    link = Link(key, {"user:user_990001"}, later, later, "fixture_later", "fixture")
    record("Relaxed ownership does not relax state", "A future ownership link is allowed only in relaxed mode; the same future state remains ineligible.", link.eligible(cutoff, "relaxed") and not link.eligible(cutoff, "strict") and not new.eligible(cutoff))
    base = {"subject_reference": "user_990002", "name": None, "email": None, "phone": None, "email_hash": None}
    record("Permitted tombstone reference", "A stable subject reference with four null direct identifiers is REDACTED; adding an email makes it PRESENT.", infer_state("ACCOUNT_TOMBSTONE", base) == "REDACTED" and infer_state("ACCOUNT_TOMBSTONE", {**base, "email": "fictional@example.test"}) == "PRESENT")
    record("Nondeletion with deletion-related words", "Explicit 'do not delete' while requesting information must not authorize deletion.", fallback_intent("Please send my information; do not delete my account.")[0] is False)
    record("Spanish deletion request", "A Spanish request to eliminate an account authorizes deletion in the temporary deterministic fallback.", fallback_intent("Quiero eliminar mi cuenta.")[0] is True)
    replica = Observation(*key, "USER_PROFILE", "PRESENT", "fixture_replica", before, before, "fixture", "replica")
    primary = Observation(*key, "USER_PROFILE", "ABSENT", "fixture_primary", before, before, "fixture")
    states, _ = reconstruct(SimpleNamespace(by_resource={key: [primary, replica]}, scopes=[]), {key}, cutoff)
    record("Replica survives primary deletion", "Independent physical copies must preserve both ABSENT primary and PRESENT replica observations.", {s.state for s in states} == {"ABSENT", "PRESENT"})
    line = '2026-01-30T00:00:00Z [INFO] [account_service] [tr-fixture] profile_lookup_completed: resource_id="account_990001" rows="0" http_status="404"'
    parsed = EvidenceIndex.parse_log(line)
    record("Bracketed log parsing", "Service, trace and completion event must survive a non-logfmt header.", parsed[1]["service"] == "account_service" and parsed[1]["trace_id"] == "tr-fixture" and parsed[1]["event"] == "profile_lookup_completed")
    return results

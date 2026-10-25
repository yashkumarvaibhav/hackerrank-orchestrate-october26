"""Candidate ownership from request windows, never state from operation results.

Requests compete for events. Independently attributed resources remove incompatible
owners; each stable subject's primary profile is a single slot. For a primary
event we use the first compatible report boundary after it, explicitly recording
this inference. Optional downstream copies retain all overlapping windows. Ties
remain candidate sets unless account-only outcome compatibility leaves one owner.
We accept only singleton ownership,
and primary slots eliminate alternatives to a fixed point. No timestamp rank,
resource suffix, case number, or canonical step is used to break a tie.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from collections import defaultdict
from .models import timestamp
from .llm import fallback_intent

if TYPE_CHECKING:
    from .evidence_index import EvidenceIndex
    from .identity import IdentityIndex
    from .models import Row


class WorkflowAttribution:
    def __init__(self, inputs: dict[str, list[Row]], identity: IdentityIndex, index: EvidenceIndex,
                 token_owners: dict[str, set[str]]) -> None:
        self.identity, self.index, self.token_owners = identity, index, token_owners
        self.requests = inputs["sample_deletion_requests"] + inputs["deletion_requests"]
        self.events = [a for a in inputs["system_activity"] if a["source_system"] == "deletion_worker"
            and a["event_type"] in {"DELETE_RECORD", "ANONYMIZE_RECORD", "REDACT_RECORD", "DISABLE_DATA_FLOW", "BLOCK_RESTORE"}]
        self.cache = {}

    def resolve(self, cutoff: str, mode: str) -> tuple[dict[str, list[dict]], dict[str, list[dict]]]:
        cache_key = cutoff, mode
        if cache_key in self.cache:
            return self.cache[cache_key]
        owners, primary = self._link_owners(cutoff, mode)
        requests = self._active_requests(cutoff, mode)
        candidates = self._candidates(cutoff, owners, primary, requests)
        self._eliminate_primary_slots(candidates, primary)
        self.cache[cache_key] = self._classify(candidates, primary)
        return self.cache[cache_key]

    def _link_owners(self, cutoff, mode):
        """Owners from independently grounded links, and each subject's primary profiles."""
        owners = defaultdict(set)
        for link in self.index.links:
            if link.eligible(cutoff, mode):
                for token in link.subject_tokens:
                    owners[link.key] |= self.token_owners.get(token, set())
        primary = defaultdict(set)
        for key, users in owners.items():
            if key[0] == "account_service":
                for uid in users:
                    primary[uid].add(key)
        return owners, primary

    def _active_requests(self, cutoff, mode):
        """(case, user) pairs for deletion requests whose window is visible at the cutoff."""
        requests = []
        for case in self.requests:
            if timestamp(case["requested_at"]) > timestamp(cutoff) or fallback_intent(case["request_text"])[0] is False:
                continue
            if mode == "strict" and timestamp(case["reported_at"]) > timestamp(cutoff):
                continue
            uid, _, _ = self.identity.resolve(case["email"], cutoff, mode)
            if uid:
                requests.append((case, uid))
        return requests

    def _candidates(self, cutoff, owners, primary, requests):
        """One candidate record per visible worker event, with its possible owners."""
        # Non-primary events need an independent same-window workflow anchor;
        # an otherwise empty window is not evidence of an entire anonymous run.
        anchors = defaultdict(set)
        for event in self.events:
            if timestamp(event["event_time"]) > timestamp(cutoff):
                continue
            key = event["target_system"], event["resource_id"]
            for case, uid in requests:
                if uid in owners[key] and case["requested_at"] <= event["event_time"] <= case["reported_at"]:
                    anchors[case["case_id"]].add(key)
        candidates = []
        for event in self.events:
            if timestamp(event["event_time"]) > timestamp(cutoff):
                continue
            key = event["target_system"], event["resource_id"]
            eligible = [(c, uid) for c, uid in requests
                if c["requested_at"] <= event["event_time"] <= c["reported_at"]
                and (not owners[key] or uid in owners[key])]
            if not eligible:
                continue
            # Temporal inference and outcome compatibility are ownership-only;
            # neither reported claim establishes the resource's state.
            boundary = min(c["reported_at"] for c, uid in eligible)
            if key[0] == "account_service" or owners[key]:
                eligible = [(c, uid) for c, uid in eligible if c["reported_at"] == boundary]
            choices = {uid for c, uid in eligible}
            if key[0] == "account_service":
                choices = {uid for uid in choices if not primary[uid] or key in primary[uid]}
                if len(choices) > 1:
                    outcomes = {"COMPLETE": {"SUCCESS"}, "NOT_STARTED": {"FAILED"},
                                "PARTIALLY_COMPLETE": {"PARTIAL", "SUCCESS"}}
                    compatible = {uid for c, uid in eligible if uid in choices
                                  and event.get("reported_result") in outcomes.get(c.get("reported_status"), set())}
                    if len(compatible) == 1:
                        choices = compatible
            # An unanchored peer is still a possible owner. Requiring an anchor
            # is an acceptance check, not permission to eliminate other peers.
            anchored_users = {uid for c, uid in eligible if any(anchor[0] == "account_service" for anchor in anchors[c["case_id"]])}
            candidates.append({"event": event, "key": key, "choices": choices, "boundary": boundary,
                               "anchored_users": anchored_users, "independent_owners": owners[key]})
        return candidates

    @staticmethod
    def _eliminate_primary_slots(candidates, primary):
        """Eliminate already-attributed primary profiles until nothing changes."""
        # Do not assign by iteration order: competing singleton profiles for one
        # subject remain ambiguous.
        changed = True
        while changed:
            changed = False
            singleton_primary = defaultdict(set)
            for item in candidates:
                if item["key"][0] == "account_service" and len(item["choices"]) == 1:
                    singleton_primary[next(iter(item["choices"]))].add(item["key"])
            for uid, keys in singleton_primary.items():
                if not primary[uid] and len(keys) == 1:
                    primary[uid] |= keys
                    changed = True
            for item in candidates:
                if item["key"][0] == "account_service":
                    remaining = {uid for uid in item["choices"] if not primary[uid] or item["key"] in primary[uid]}
                    if remaining != item["choices"]:
                        item["choices"] = remaining
                        changed = True

    @staticmethod
    def _classify(candidates, primary):
        """Accept only singleton, anchored, unique-slot ownership; the rest stays ambiguous."""
        # A unique profile slot cannot absorb two competing anonymous resources.
        singleton_slots = defaultdict(set)
        key_claimants = defaultdict(set)
        for item in candidates:
            if len(item["choices"]) == 1:
                uid = next(iter(item["choices"]))
                key_claimants[item["key"]].add(uid)
                if item["key"][0] in {"account_service", "analytics_platform"}:
                    singleton_slots[uid, item["key"][0]].add(item["key"])
        accepted, ambiguous = defaultdict(list), defaultdict(list)
        for item in candidates:
            event, key, choices = item["event"], item["key"], item["choices"]
            detail = {"system_id": key[0], "resource_id": key[1], "activity_id": event["activity_id"],
                "event_time": event["event_time"], "report_boundary": item["boundary"],
                "candidate_users": sorted(choices), "method": "workflow_window_report_boundary_elimination"}
            if len(choices) == 1:
                uid = next(iter(choices))
                single_slot = key[0] not in {"account_service", "analytics_platform"} or len(singleton_slots[uid, key[0]]) == 1
                anchored = key[0] == "account_service" or bool(item["independent_owners"]) or uid in item["anchored_users"]
                if anchored and single_slot and len(key_claimants[key]) == 1 and (key[0] != "account_service" or primary[uid] == {key}):
                    accepted[uid].append(detail)
                    continue
                detail["ambiguity_reason"] = ("no_independent_primary_anchor" if not anchored else
                    "competing_profile_resources_for_one_subject" if not single_slot else
                    "conflicting_lifetime_claimants" if len(key_claimants[key]) > 1 else "primary_slot_not_unique")
            else:
                detail["ambiguity_reason"] = "multiple_eligible_subjects"
            for uid in choices:
                ambiguous[uid].append(detail)
        return accepted, ambiguous

    def resources_for(self, user_id: str, cutoff: str, mode: str) -> tuple[list[dict], list[dict]]:
        accepted, ambiguous = self.resolve(cutoff, mode)
        return accepted.get(user_id, []), ambiguous.get(user_id, [])

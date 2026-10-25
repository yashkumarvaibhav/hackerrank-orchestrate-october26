import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit.workflow import WorkflowAttribution
from audit.models import Link, Observation
from audit.policy import Policy
from audit.planner import plan
from audit.investigation import investigation_reasons

AT = "2026-01-30T11:00:00Z"
CUTOFF = "2026-02-01T00:00:00Z"


def case(name, uid, reported="2026-01-30T12:00:00Z"):
    return {"case_id": name, "email": uid, "request_text": "Please delete the account.",
        "requested_at": "2026-01-29T00:00:00Z", "reported_at": reported, "audit_at": CUTOFF}


def event(name, system, resource, operation="DELETE_RECORD", at=AT):
    return {"activity_id": name, "source_system": "deletion_worker", "target_system": system,
        "resource_id": resource, "event_type": operation, "event_time": at, "reported_result": "FAILED"}


def resolver(cases, events, ownership=()):
    links = [Link((sys, rid), {uid}, AT, AT, "fixture_link", "fixture") for sys, rid, uid in ownership]
    identity = SimpleNamespace(resolve=lambda email, cutoff, mode: (email, set(), []))
    index = SimpleNamespace(links=links)
    owners = {c["email"]: {c["email"]} for c in cases}
    return WorkflowAttribution({"sample_deletion_requests": cases, "deletion_requests": [], "system_activity": events}, identity, index, owners)


class WorkflowTests(unittest.TestCase):
    def test_uncertainty_does_not_make_a_violation(self):
        obs = Observation("account_service", "account_990001", "USER_PROFILE", "ABSENT", "fixture_state", AT, AT, "fixture")
        result = plan({"case_id": "fixture_1"}, [obs], Policy([{"data_category": "USER_PROFILE", "required_action": "DELETE"}]),
            {"uncertainty": ["account_resource_unattributed", "state_unavailable:other"]})
        self.assertEqual(result.deletion_status, "COMPLETE")
        self.assertFalse(result.diagnostics["has_violation"])
        self.assertEqual(result.steps[0]["evidence_id"], "fixture_state")

    def test_no_violation_and_no_verification_is_complete_empty(self):
        result = plan({"case_id": "fixture_1"}, [], Policy([]), {"uncertainty": []})
        self.assertEqual(result.deletion_status, "COMPLETE")
        self.assertEqual(result.steps, [])
        self.assertEqual(result.diagnostics["status_basis"], "no_observed_violation_no_verification")
        self.assertFalse(result.diagnostics["has_violation"])

    def test_future_retained_check_does_not_claim_current_presence(self):
        obs = Observation("search_service", "search_990001", "SEARCH_INDEX_ENTRY", "PRESENT", "fixture_state", AT, AT, "fixture")
        policy = Policy([{"data_category": "SEARCH_INDEX_ENTRY", "required_action": "DELETE"},
                         {"data_category": "SECURITY_AUDIT_LOG", "required_action": "RETAIN"}])
        obligations = [(('security_service', 'audit_record_990001'), 'SECURITY_AUDIT_LOG')]
        result = plan({"case_id": "fixture_1"}, [obs], policy, {"uncertainty": []}, obligations)
        security = [s for s in result.steps if s["system_id"] == "security_service"]
        self.assertEqual(len(security), 1)
        self.assertEqual(security[0]["evidence_id"], "")
        self.assertEqual(security[0]["operation"], "VERIFY_RECORD_PRESENT")
        absent = Observation("search_service", "search_990001", "SEARCH_INDEX_ENTRY", "ABSENT", "fixture_state", AT, AT, "fixture")
        complete = plan({"case_id": "fixture_1"}, [absent], policy, {"uncertainty": []}, obligations)
        self.assertEqual(complete.deletion_status, "COMPLETE")
        self.assertFalse(any(s["system_id"] == "security_service" for s in complete.steps))

    def test_single_window_resource_and_failed_claim_only_link_ownership(self):
        wf = resolver([case("fixture_1", "subject-a")], [event("event-a", "account_service", "account_990001")])
        links, ambiguity = wf.resources_for("subject-a", CUTOFF, "strict")
        self.assertEqual([x["resource_id"] for x in links], ["account_990001"])
        self.assertFalse(ambiguity)
        self.assertFalse(any("state" in x or "reported_result" in x for x in links))

    def test_shared_window_eliminates_already_attributed_primary(self):
        cases = [case("fixture_1", "subject-a"), case("fixture_2", "subject-b")]
        events = [event("event-a", "account_service", "account_990001"), event("event-b", "account_service", "account_990002")]
        ownership = [("account_service", "account_990001", "subject-a")]
        wf = resolver(cases, events, ownership)
        links, ambiguity = wf.resources_for("subject-b", CUTOFF, "strict")
        self.assertEqual([x["resource_id"] for x in links], ["account_990002"])
        self.assertFalse(ambiguity)
        reverse = resolver(cases[::-1], events[::-1], ownership)
        self.assertEqual(wf.resources_for("subject-b", CUTOFF, "strict"), reverse.resources_for("subject-b", CUTOFF, "strict"))

    def test_interchangeable_profiles_stay_ambiguous(self):
        cases = [case("fixture_1", "subject-a"), case("fixture_2", "subject-b")]
        events = [event("event-a", "account_service", "account_990001"), event("event-b", "account_service", "account_990002")]
        wf = resolver(cases, events)
        links, ambiguity = wf.resources_for("subject-a", CUTOFF, "strict")
        self.assertFalse(links)
        self.assertEqual(len(ambiguity), 2)

    def test_account_outcome_singleton_breaks_only_ownership_ties(self):
        for status, result, other in [("COMPLETE", "SUCCESS", "NOT_STARTED"),
                                      ("NOT_STARTED", "FAILED", "COMPLETE"),
                                      ("PARTIALLY_COMPLETE", "PARTIAL", "COMPLETE"),
                                      ("PARTIALLY_COMPLETE", "SUCCESS", "NOT_STARTED")]:
            with self.subTest(status=status, result=result):
                cases = [dict(case("fixture_1", "subject-a"), reported_status=status),
                         dict(case("fixture_2", "subject-b"), reported_status=other)]
                worker = dict(event("event-a", "account_service", "account_990001"), reported_result=result)
                wf = resolver(cases, [worker])
                links, ambiguity = wf.resources_for("subject-a", CUTOFF, "strict")
                self.assertEqual([x["resource_id"] for x in links], ["account_990001"])
                self.assertFalse(ambiguity)
                self.assertEqual(wf.resources_for("subject-b", CUTOFF, "strict"), ([], []))
                self.assertFalse(any("state" in x or "reported_result" in x for x in links))

    def test_outcome_filter_preserves_ties_nonaccounts_and_primary_slots(self):
        cases = [dict(case("fixture_1", "subject-a"), reported_status="COMPLETE"),
                 dict(case("fixture_2", "subject-b"), reported_status="PARTIALLY_COMPLETE")]
        for result in ("SUCCESS", "FAILED", "UNKNOWN"):
            with self.subTest(result=result):
                worker = dict(event("event-a", "account_service", "account_990001"), reported_result=result)
                links, ambiguity = resolver(cases, [worker]).resources_for("subject-a", CUTOFF, "strict")
                self.assertFalse(links)
                self.assertEqual(ambiguity[0]["candidate_users"], ["subject-a", "subject-b"])
        third = dict(case("fixture_3", "subject-c"), reported_status="NOT_STARTED")
        worker = dict(event("event-a", "account_service", "account_990001"), reported_result="SUCCESS")
        links, ambiguity = resolver(cases + [third], [worker]).resources_for("subject-c", CUTOFF, "strict")
        self.assertFalse(links)
        self.assertEqual(ambiguity[0]["candidate_users"], ["subject-a", "subject-b", "subject-c"])
        cases[1]["reported_status"] = "NOT_STARTED"
        worker = dict(event("event-a", "analytics_platform", "analytics_990001"), reported_result="SUCCESS")
        known = [("account_service", "account_990011", "subject-a")]
        links, ambiguity = resolver(cases, [worker], known).resources_for("subject-a", CUTOFF, "strict")
        self.assertFalse(links)
        self.assertEqual(ambiguity[0]["candidate_users"], ["subject-a", "subject-b"])
        worker["target_system"], worker["resource_id"] = "account_service", "account_990001"
        # The primary-slot filter already leaves b; a mismatched claim cannot erase it.
        links, ambiguity = resolver(cases, [worker], known).resources_for("subject-b", CUTOFF, "strict")
        self.assertEqual([x["resource_id"] for x in links], ["account_990001"])
        self.assertFalse(ambiguity)

    def test_multiple_singleton_profiles_are_not_assigned_by_order(self):
        wf = resolver([case("fixture_1", "subject-a")], [event("event-a", "account_service", "account_990001"),
            event("event-b", "account_service", "account_990002")])
        links, ambiguity = wf.resources_for("subject-a", CUTOFF, "strict")
        self.assertFalse(links)
        self.assertEqual(len(ambiguity), 2)

    def test_nonprimary_without_independent_anchor_not_adopted(self):
        wf = resolver([case("fixture_1", "subject-a")], [event("event-a", "analytics_platform", "analytics_990001", "ANONYMIZE_RECORD")])
        links, _ = wf.resources_for("subject-a", CUTOFF, "strict")
        self.assertFalse(links)

    def test_unanchored_peer_is_not_eliminated_to_force_optional_ownership(self):
        cases = [case("fixture_1", "subject-a"), case("fixture_2", "subject-b")]
        events = [event("event-a", "account_service", "account_990001"),
                  event("event-c", "analytics_platform", "analytics_990003", "ANONYMIZE_RECORD")]
        known = [("account_service", "account_990001", "subject-a")]
        links, ambiguity = resolver(cases, events, known).resources_for("subject-a", CUTOFF, "strict")
        self.assertFalse(any(x["resource_id"] == "analytics_990003" for x in links))
        unknown = next(x for x in ambiguity if x["resource_id"] == "analytics_990003")
        self.assertEqual(unknown["candidate_users"], ["subject-a", "subject-b"])

    def test_event_after_report_is_not_in_the_workflow_window(self):
        wf = resolver([case("fixture_1", "subject-a")], [event("event-a", "account_service", "account_990001", at="2026-01-30T12:00:01Z")])
        self.assertEqual(wf.resources_for("subject-a", CUTOFF, "strict"), ([], []))

    def test_optional_anonymous_copy_keeps_overlapping_report_boundaries(self):
        cases = [case("fixture_1", "subject-a"), case("fixture_2", "subject-b", reported="2026-01-30T13:00:00Z")]
        events = [event("event-a", "account_service", "account_990001"),
            event("event-b", "account_service", "account_990002"),
            event("event-c", "analytics_platform", "analytics_990001", "ANONYMIZE_RECORD")]
        known = [("account_service", "account_990001", "subject-a"), ("account_service", "account_990002", "subject-b")]
        links, ambiguity = resolver(cases, events, known).resources_for("subject-a", CUTOFF, "strict")
        self.assertFalse(any(x["resource_id"] == "analytics_990001" for x in links))
        self.assertTrue(any(x["resource_id"] == "analytics_990001" for x in ambiguity))

    def test_existing_analytics_record_does_not_prove_no_second_copy(self):
        cases = [case("fixture_1", "subject-a"), case("fixture_2", "subject-b")]
        events = [event("event-a", "account_service", "account_990001"),
            event("event-b", "account_service", "account_990002"),
            event("event-c", "analytics_platform", "analytics_990003", "ANONYMIZE_RECORD")]
        known = [("account_service", "account_990001", "subject-a"), ("account_service", "account_990002", "subject-b"),
                 ("analytics_platform", "analytics_990001", "subject-a")]
        links, ambiguity = resolver(cases, events, known).resources_for("subject-b", CUTOFF, "strict")
        self.assertFalse(any(x["resource_id"] == "analytics_990003" for x in links))
        self.assertTrue(any(x["resource_id"] == "analytics_990003" for x in ambiguity))

    def test_investigate_only_resolvable_reasons(self):
        d = {"uncertainty": ["state_unavailable:account", "account_resource_unattributed", "workflow_ownership_ambiguous",
            "policy_condition_unconfirmed:retention_period", "dependency_order_conflict:a->b"]}
        self.assertEqual(investigation_reasons(d), ["missing_account_attribution", "unavailable_state"])
        self.assertEqual(investigation_reasons(d, include_gaps=False), [])
        self.assertEqual(investigation_reasons({"uncertainty": ["intent_uncertain", "ownership_conflict:account"],
            "artifact_only_evidence": ["fixture_pdf"]}), ["artifact_only_evidence", "conflicting_ownership", "unclear_intent"])


if __name__ == "__main__":
    unittest.main()

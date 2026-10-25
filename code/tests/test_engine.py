import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from dataclasses import replace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit.config import Config
from audit.models import Decision, Link, Observation
from audit.evidence_index import EvidenceIndex
from audit.identity import IdentityIndex
from audit.llm import GroqStub, fallback_intent
from audit.policy import Policy
from audit.planner import plan
from audit.serializer import write_output, validate
from audit.state import reconstruct
from evaluation.custom_cases import run_custom_cases
from evaluation.scoring import evaluate


class EngineTests(unittest.TestCase):
    def test_synthetic_scenarios(self):
        for result in run_custom_cases():
            with self.subTest(name=result["name"]):
                self.assertTrue(result["passed"])

    def test_history_chain_old_hash(self):
        identities = [{"user_id": "user_999001", "email": "new@example.test", "phone": "+1 202 555 0199",
            "email_hash": "a" * 64, "updated_at": "2026-01-01T00:00:00Z"}]
        changes = [{"user_id": "user_999001", "old_value": "old@example.test", "new_value": "middle@example.test", "event_time": "2025-01-01T00:00:00Z"},
            {"user_id": "user_999001", "old_value": "middle@example.test", "new_value": "new@example.test", "event_time": "2026-01-01T00:00:00Z"},
            {"user_id": "user_999001", "old_value": "b" * 64, "new_value": "a" * 64, "event_time": "2026-01-01T00:00:00Z"}]
        identity = IdentityIndex(identities, changes)
        uid, aliases, issues = identity.resolve("OLD@EXAMPLE.TEST", "2026-02-01T00:00:00Z")
        self.assertEqual(uid, "user_999001")
        self.assertIn("hash:" + "b" * 64, aliases)
        self.assertFalse(issues)

    def test_log_trace_joins_identifier_to_completion(self):
        index = object.__new__(EvidenceIndex)
        index.by_resource, index.links, index.edges, index.documents = {}, [], [], {}
        from collections import defaultdict
        index.by_resource = defaultdict(list)
        row = {"file_id": "fixture_1", "captured_at": "2026-01-01T10:00:00Z"}
        index._log('2026-01-01T09:00:00Z service=account_service trace_id=tr-x event=profile_lookup_started lookup_key=fictional@example.test\n'
                   '2026-01-01T09:00:02Z service=account_service trace_id=tr-x event=profile_lookup_completed resource_id=account_999001 rows=0 http_status=404', row)
        observation = index.by_resource["account_service", "account_999001"][0]
        self.assertEqual(observation.state, "ABSENT")
        self.assertIn("email:fictional@example.test", observation.subject_tokens)

    def test_future_capture_rejects_early_internal_event(self):
        obs = Observation("account_service", "account_999001", "USER_PROFILE", "ABSENT", "fixture_1",
            "2026-01-01T00:00:00Z", "2026-01-03T00:00:00Z", "fixture")
        self.assertFalse(obs.eligible("2026-01-02T00:00:00Z"))

    def test_future_internal_observation_rejected(self):
        obs = Observation("account_service", "account_999001", "USER_PROFILE", "ABSENT", "fixture_1",
            "2026-01-03T00:00:00Z", "2026-01-01T00:00:00Z", "fixture")
        self.assertFalse(obs.eligible("2026-01-02T00:00:00Z"))

    def test_subject_scoped_empty_export_cannot_erase_other_subject(self):
        at = "2026-01-01T00:00:00Z"
        key = "account_service", "account_999001"
        obs = Observation(*key, "USER_PROFILE", "PRESENT", "fixture_record", at, at, "fixture")
        scope = {"system": key[0], "category": "USER_PROFILE", "resource_ids": set(),
            "captured_at": "2026-01-02T00:00:00Z", "evidence_id": "fixture_empty", "location": "fixture",
            "copy": "service", "subject_tokens": {"user:user_999002"}}
        index = SimpleNamespace(by_resource={key: [obs]}, scopes=[scope])
        states, issues = reconstruct(index, {key}, "2026-01-03T00:00:00Z", {"user:user_999001"})
        self.assertEqual(states[0].state, "PRESENT")
        self.assertEqual(states[0].evidence_id, "fixture_record")

    def test_known_source_resource_absent_from_full_account_table(self):
        key = "account_service", "account_999001"
        at = "2026-01-01T00:00:00Z"
        scope = {"system": key[0], "category": "USER_PROFILE", "resource_ids": set(),
            "captured_at": at, "evidence_id": "fixture_full", "location": "profiles", "copy": "primary"}
        states, issues = reconstruct(SimpleNamespace(by_resource={}, scopes=[scope]), {key}, at)
        self.assertEqual(states[0].state, "ABSENT")
        self.assertFalse(issues)

    def test_same_instant_cutoff_allowed(self):
        at = "2026-01-01T00:00:00Z"
        obs = Observation("account_service", "account_999001", "USER_PROFILE", "ABSENT", "fixture_1", at, at, "fixture")
        self.assertTrue(obs.eligible(at))

    def test_redacted_header_does_not_hide_pii_in_body(self):
        from audit.state import infer_state
        self.assertEqual(infer_state("SUPPORT_MESSAGE", {"requester_email": None, "requester_name": None,
            "requester_phone": None, "message_excerpt": "Contact fictional@example.test about the order."}), "PRESENT")

    def test_incomplete_keeps_future_citations_blank(self):
        rules = [{"data_category": "USER_PROFILE", "required_action": "DELETE"}]
        at = "2026-01-01T00:00:00Z"
        obs = Observation("account_service", "account_999001", "USER_PROFILE", "PRESENT", "fixture_1", at, at, "fixture")
        decision = plan({"case_id": "fixture_1"}, [obs], Policy(rules), {"uncertainty": []})
        self.assertEqual(decision.deletion_status, "INCOMPLETE")
        self.assertEqual([s["evidence_id"] for s in decision.steps], ["fixture_1", "", ""])

    def test_output_rows_follow_deletion_requests_csv_order_exactly(self):
        # Statuses here are serializer fixtures, never audit predictions.
        with (Config().dataset/'deletion_requests.csv').open(newline='') as stream:
            cases=list(csv.DictReader(stream))
        decisions=[Decision(case['case_id'],'NOT_APPLICABLE',[]) for case in reversed(cases)]
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'output.csv'
            write_output(path,decisions,cases,{})
            with path.open(newline='') as stream:
                self.assertEqual([r['case_id'] for r in csv.DictReader(stream)],
                                 [case['case_id'] for case in cases])

    def test_serializer_preserves_request_file_order_and_future_citation(self):
        with tempfile.TemporaryDirectory() as tmp:
            cases = [{"case_id": "fixture_10", "audit_at": "2026-01-01T00:00:00Z"},
                     {"case_id": "fixture_2", "audit_at": "2026-01-01T00:00:00Z"}]
            decisions = [Decision(c["case_id"], "NOT_APPLICABLE", []) for c in reversed(cases)]
            path = Path(tmp) / "output.csv"
            write_output(path, decisions, cases, {})
            with path.open() as stream:
                self.assertEqual([r["case_id"] for r in csv.DictReader(stream)], ["fixture_10", "fixture_2"])
            from audit.planner import make_step
            item = make_step("VERIFICATION", ("account_service", "account_999001"), "VERIFY_RECORD_ABSENT", "fixture_late")
            item["step_no"] = 1
            with self.assertRaisesRegex(ValueError, "Post-cutoff"):
                validate(Decision("fixture_2", "COMPLETE", [item]), cases[1], {"fixture_late": "2026-01-02T00:00:00Z"})

    def test_stub_cache_model_and_purpose_separation(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Config(cache_dir=Path(tmp), groq_model="fixture-model-a")
            client = GroqStub(config)
            first = client.classify_intent("Delete the account.")
            second = client.classify_intent("Delete the account.")
            self.assertEqual(first, second)
            self.assertEqual(client.stats["cache_hits"], 1)
            self.assertEqual(client.stats["live_calls"], 0)
            other = GroqStub(replace(config, groq_model="fixture-model-b"))
            self.assertNotEqual(first["cache_key"], other.classify_intent("Delete the account.")["cache_key"])

    def test_scorer_penalizes_extra_steps(self):
        from audit.planner import make_step
        step = make_step("VERIFICATION", ("account_service", "account_999001"), "VERIFY_RECORD_ABSENT", "fixture_1")
        step["step_no"] = 1
        extra = {**step, "step_no": 2, "resource_id": "account_999002"}
        result = evaluate([Decision("fixture_1", "COMPLETE", [step, extra])],
            [{"case_id": "fixture_1", "deletion_status": "COMPLETE", "steps_json": json.dumps([step])}])
        self.assertEqual(result["step_accuracy"], 0.5)
        self.assertEqual(result["field_accuracy"], 0.5)
        self.assertEqual(result["sequence_accuracy"], 0)

    def test_uncertain_case_investigator_has_tool_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = GroqStub(Config(cache_dir=Path(tmp), max_rounds=2, max_tool_calls=3))
            client.complete = lambda *a, **kw: {"tool_calls": [{"name": "fixture", "arguments": {}}] * 5}
            tools = SimpleNamespace(schemas=lambda: [], dispatch=lambda name, args: {"ok": True})
            result = client.investigate({}, tools, {})
            self.assertEqual(result, {"status": "tool_limit", "tool_calls": 3})

    def test_investigator_does_not_send_full_workflow_diagnostics(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = GroqStub(Config(cache_dir=Path(tmp)))
            captured = []
            def complete(purpose, messages, tools):
                captured.extend(messages)
                return {"status": "deferred"}
            client.complete = complete
            tools = SimpleNamespace(schemas=lambda: [])
            client.investigate({"case_id": "fixture_1", "request_text": "Unclear intent"}, tools,
                {"uncertainty": ["intent_uncertain"], "workflow_ambiguous": "large-unused-context" * 10000,
                 "observations": "large-unused-context" * 10000, "investigation_reasons": ["unclear_intent"]})
            user = next(m["content"] for m in captured if m["role"] == "user")
            self.assertLess(len(user), 1000)
            self.assertNotIn("large-unused-context", user)


if __name__ == "__main__":
    unittest.main()

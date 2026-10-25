"""Named audit stages (intent, identity, evidence, state, policy, plan, review, validate, investigate) over one case."""
from __future__ import annotations
from typing import TYPE_CHECKING

from collections import defaultdict
from .loaders import load_inputs
from .identity import IdentityIndex
from .evidence_index import EvidenceIndex, category_for, resource_system
from .llm import GroqStub, fallback_intent
from .models import Decision, tokens, timestamp, RESOURCE
from .policy import Policy
from .planner import plan
from .state import reconstruct, exposed_identifier_fields
from .tools import AuditTools
from .workflow import WorkflowAttribution
from .investigation import investigation_reasons

if TYPE_CHECKING:
    from .config import Config
    from .models import Row


class AuditEngine:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.inputs = load_inputs(config.dataset)
        self.identity = IdentityIndex(self.inputs["user_identities"], self.inputs["user_audit_log"])
        self.policy = Policy(self.inputs["deletion_rules"])
        if config.live:
            from .live import LiveLLM
            self.llm = LiveLLM(config)
        else:
            self.llm = GroqStub(config)
        self.index = EvidenceIndex(config, self.inputs, self.llm, self.identity)
        if config.live:
            self.llm.prepare_intents(self.inputs['deletion_requests'] + self.inputs['sample_deletion_requests'])
        self.citation_times = {r["file_id"]: r["captured_at"] for r in self.inputs["evidence_files"]}
        self.citation_times.update({r["activity_id"]: r["event_time"] for r in self.inputs["system_activity"]})
        self.citation_times.update({r["audit_id"]: r["event_time"] for r in self.inputs["user_audit_log"]})
        self.token_owners = defaultdict(set)
        for uid in self.identity.identities:
            for alias in self.identity.aliases(uid, "9999-01-01T00:00:00Z", "relaxed"):
                self.token_owners[alias].add(uid)
        self.workflow = WorkflowAttribution(self.inputs, self.identity, self.index, self.token_owners)

    def audit(self, case: Row, mode: str | None = None, _investigated: bool = False, intent_override: dict | None = None,
              reviewer_result: dict | None = None, tool_budget: int | None = None) -> Decision:
        if not _investigated and getattr(self.config,'live',False) and isinstance(getattr(self,'index',None),EvidenceIndex):
            previous_index, previous_workflow = self.index, self.workflow
            self.index = previous_index.fork()
            self.workflow = WorkflowAttribution(self.inputs,self.identity,self.index,self.token_owners)
            try:
                return self._audit(case,mode,_investigated,intent_override,reviewer_result,tool_budget)
            finally:
                self.index, self.workflow = previous_index, previous_workflow
        return self._audit(case,mode,_investigated,intent_override,reviewer_result,tool_budget)

    def _audit(self, case, mode=None, _investigated=False, intent_override=None, reviewer_result=None, tool_budget=None):
        s = self.audit_state(case, mode, _investigated, intent_override,tool_budget)
        self.stage_intent(s)
        if s.get("decision") is None:
            for stage in (self.stage_identity, self.stage_evidence, self.stage_state,
                          self.stage_policy, self.stage_plan):
                stage(s)
            s['reviewer_result'] = reviewer_result
            self.stage_plan_reviewer(s)
        self.stage_validate(s)
        if self.should_investigate(s):
            self.stage_investigator(s)
        decision = s["decision"]
        if decision.diagnostics.get("authorization_resolved") is False:
            decision.diagnostics.update(authorization_unresolved=True, status_basis="unresolved_authorization")
            decision.diagnostics["uncertainty"] = sorted(set(decision.diagnostics["uncertainty"] + ["authorization_unresolved"]))
            return Decision(case["case_id"], "INCOMPLETE", [], decision.diagnostics)
        return decision

    def audit_state(self, case: Row, mode: str | None = None, _investigated: bool = False,
                    intent_override: dict | None = None, tool_budget: int | None = None) -> dict:
        return {"case": case, "mode": mode or self.config.attribution,
                "investigated": _investigated, "intent_override": intent_override,
                "tool_budget":max(0,min(6,getattr(self.config,'max_tool_calls',6),tool_budget if tool_budget is not None else 6))}

    @staticmethod
    def should_investigate(s: dict) -> bool:
        return s["diagnostics"]["needs_investigation"] and (not s["investigated"] or s.get('reviewer_handoff_pending', False))

    def stage_intent(self, s: dict) -> None:
        case, mode = s["case"], s["mode"]
        _investigated, intent_override = s["investigated"], s["intent_override"]
        intent = self.llm.classify_intent(case["request_text"])
        authorized, intent_source = fallback_intent(case["request_text"])
        disagreement = False
        if self.config.live:
            authorized = intent['authorized']
            intent_source = 'validated_llm_quote' if intent.get('primary') else 'regex_pending_investigation'
            disagreement = intent['disagreement']
        if intent_override is not None:
            authorized, intent_source = intent_override, 'investigator_quote_validated' 
            disagreement = False
        diagnostics = {"attribution_mode": mode, "intent_source": intent_source, "llm_intent": "stub",
            "uncertainty": [], "pending_artifacts": [], "ownership_links": {},
            "authorization_resolved": type(authorized) is bool}
        failures = [{'stage': stage, **failure} for stage, failure in
                    getattr(self.llm, 'intent_failures', {}).get(case['request_text'], {}).items()]
        if authorized is not False or disagreement:
            # A global media outage can hide the subject link itself. Conservatively
            # recover every applicable case, even when the unread file has no aliases.
            failures.extend(getattr(self.index, 'media_failures', []))
            failures.extend({'stage': 'media', 'status': 'unavailable', 'reason': error['error'], 'file_id': error['file_id']}
                            for error in getattr(self.index, 'extraction_errors', [])
                            if self.index.manifest.get(error['file_id'], {}).get('file_path', '').lower().endswith(('.png', '.pdf')))
        if failures:
            diagnostics['stage_failures'] = failures
        if disagreement:
            diagnostics['uncertainty'].append('intent_disagreement')
        diagnostics['llm_intent'] = intent if self.config.live else 'stub'
        if authorized is False and (not disagreement or _investigated):
            diagnostics.update(needs_investigation=False, has_violation=False)
            s["decision"] = Decision(case["case_id"], "NOT_APPLICABLE", [], diagnostics)
        if authorized is None:
            diagnostics["uncertainty"].append("intent_uncertain")
        s.update(authorized=authorized, diagnostics=diagnostics)

    def stage_identity(self, s: dict) -> None:
        case, mode, diagnostics = s["case"], s["mode"], s["diagnostics"]
        uid, aliases, issues = self.identity.resolve(case["email"], case["audit_at"], mode)
        diagnostics["user_id"] = uid
        diagnostics["uncertainty"].extend(issues)
        s.update(uid=uid, aliases=aliases)

    def stage_evidence(self, s: dict) -> None:
        case, mode, diagnostics = s["case"], s["mode"], s["diagnostics"]
        uid, aliases = s["uid"], s["aliases"]
        keys, sources = self.index.resources_for(aliases, case["audit_at"], mode)
        diagnostics["workflow_links"] = []
        diagnostics["workflow_new_resources"] = []
        diagnostics["workflow_ambiguous"] = []
        if uid and self.config.workflow_attribution:
            links, ambiguous = self.workflow.resources_for(uid, case["audit_at"], mode)
            diagnostics["workflow_links"] = links
            diagnostics["workflow_ambiguous"] = ambiguous
            for link in links:
                key = link["system_id"], link["resource_id"]
                if key not in keys:
                    diagnostics["workflow_new_resources"].append("/".join(key))
                keys.add(key)
                sources[key].append({"evidence_id": link["activity_id"], "observed_at": link["event_time"],
                    "captured_at": link["event_time"], "location": link["method"]})
            if ambiguous:
                diagnostics["uncertainty"].append("workflow_ownership_ambiguous")
        # Conflicting lifetime ownership must not silently transfer another subject's state.
        conflicts = set()
        for key in keys:
            owners = set()
            for link in self.index.resource_links[key]:
                if link.eligible(case["audit_at"], mode):
                    for token in link.subject_tokens:
                        owners |= self.token_owners.get(token, set())
            if owners - {uid}:
                conflicts.add(key)
                diagnostics["uncertainty"].append("ownership_conflict:" + "/".join(key))
        keys -= conflicts
        diagnostics["ownership_links"] = {"/".join(k): sorted({s["evidence_id"] for s in v}) for k, v in sorted(sources.items())}
        if not any(k[0] == "account_service" for k in keys):
            diagnostics["uncertainty"].append("account_resource_unattributed")
        s["keys"] = keys

    def stage_state(self, s: dict) -> None:
        case, diagnostics = s["case"], s["diagnostics"]
        keys, aliases = s["keys"], s["aliases"]
        observations, issues = reconstruct(self.index, keys, case["audit_at"], aliases)
        diagnostics["uncertainty"].extend(issues)
        diagnostics["artifact_only_evidence"] = []
        for eid in self.index.artifact_pending:
            text = self.index.documents.get(eid, "")
            if tokens(text) & aliases and timestamp(self.citation_times[eid]) <= timestamp(case["audit_at"]):
                diagnostics["pending_artifacts"].append(eid)
                diagnostics["uncertainty"].append("artifact_semantics_deferred:" + eid)
                artifact_keys = {(resource_system(rid), rid) for rid in RESOURCE.findall(text)}
                observed_keys = {o.key for o in observations}
                if artifact_keys - observed_keys or (not observations and not artifact_keys):
                    diagnostics["artifact_only_evidence"].append(eid)
        if self.index.extraction_errors:
            diagnostics["uncertainty"].append("artifact_extraction_errors")
        # Provenance state is restricted independently from relaxed ownership.
        assert all(o.eligible(case["audit_at"]) for o in observations)
        diagnostics["observations"] = [{"system_id": o.system_id, "resource_id": o.resource_id,
            "category": o.category, "state": o.state, "evidence_id": o.evidence_id,
            "observed_at": o.observed_at, "captured_at": o.captured_at, "copy": o.copy,
            "retention_until": o.data.get('retention_until'), "legal_hold_active":o.data.get('legal_hold_active'),
            "exposed_identifier_fields": exposed_identifier_fields(o.data, linking=o.category in {"ANALYTICS_PROFILE","PRODUCT_TELEMETRY"})} for o in observations]
        s["observations"] = observations

    def stage_policy(self, s: dict) -> None:
        # Retention obligations are prepared here; plan() still owns policy.assess().
        keys, observations = s["keys"], s["observations"]
        obligations = []
        if self.config.retained_verification_obligations:
            observed_keys = {o.key for o in observations}
            for key in keys - observed_keys:
                category = category_for(key[0])
                if self.policy.rules.get(category, {}).get("required_action") == "RETAIN" and category != "BACKUP_ARCHIVE":
                    obligations.append((key, category))
        s["obligations"] = obligations

    def stage_plan(self, s: dict) -> None:
        case, diagnostics = s["case"], s["diagnostics"]
        observations, obligations = s["observations"], s["obligations"]
        dependencies = [(downstream, source) for downstream, source, at, captured, _ in self.index.edges
                        if timestamp(at) <= timestamp(case['audit_at']) and timestamp(captured) <= timestamp(case['audit_at'])]
        decision = plan(case, observations, self.policy, diagnostics, obligations, dependencies)
        s["decision"] = decision

    def stage_validate(self, s: dict) -> None:
        from .serializer import validate
        case, diagnostics, decision = s["case"], s["diagnostics"], s["decision"]
        if decision.deletion_status == "NOT_APPLICABLE":
            validate(decision, case, self.citation_times)
            return
        positions = {(s["system_id"], s["resource_id"]): i for i, s in enumerate(decision.steps)
                     if s["phase"] == "REMEDIATION" and s["operation"] in {"DELETE_RECORD", "REDACT_RECORD", "ANONYMIZE_RECORD"}}
        for downstream, source, at, captured, eid in self.index.edges:
            if timestamp(at) > timestamp(case["audit_at"]) or timestamp(captured) > timestamp(case["audit_at"]):
                continue
            if downstream in positions and source in positions and positions[source] < positions[downstream]:
                diagnostics["uncertainty"].append("dependency_order_conflict:" + source[1] + "->" + downstream[1])
        diagnostics["uncertainty"] = sorted(set(diagnostics["uncertainty"]))
        diagnostics["investigation_reasons"] = investigation_reasons(diagnostics, self.config.alias_investigation)
        diagnostics["needs_investigation"] = bool(diagnostics["investigation_reasons"])
        if not self.should_investigate(s):
            diagnostics["investigation"] = {"status": "not_needed" if not s["investigated"] else "already_investigated", "tool_calls": 0}
        if diagnostics["authorization_resolved"]:
            validate(decision, case, self.citation_times)

    def stage_plan_reviewer(self, s: dict) -> None:
        if s.get('authorized') is not True or not self.config.live:
            return
        review = s.get('reviewer_result')
        if review is None:
            review = self.llm.review_plan(s['case'], AuditTools(self, s['case'], s['aliases'], s['keys'], s['mode']),
                                          s['diagnostics'], s['decision'].steps)
            # Authorization can first resolve inside the intent investigator.
            # Allow its newly created review one handoff, then retain it on replan.
            s['reviewer_handoff_pending'] = bool(review['handoff'])
        s['diagnostics']['plan_review'] = review
        s['diagnostics']['reviewer_handoff'] = review['handoff']
        s['diagnostics']['reviewer_handoff_brief'] = review.get('brief')

    def stage_investigator(self, s: dict) -> None:
        case, mode, diagnostics = s["case"], s["mode"], s["diagnostics"]
        aliases, keys = s["aliases"], s["keys"]
        authorized, _investigated = s["authorized"], s["investigated"]
        if self.should_investigate(s):
            result = self.llm.investigate(case, AuditTools(self, case, aliases, keys, mode,s.get('tool_budget',6)), diagnostics)
            diagnostics['investigation'] = result
            diagnostics['investigation_history'] = [result]
            if result.get('status') == 'unavailable':
                return  # Keep the code plan; partial model facts are unusable.
            if self.config.live:
                accepted, rejected = 0, []
                for fact in result.get('facts', []):
                    if not isinstance(fact,dict):
                        rejected.append('not_object'); continue
                    eid = fact.get('evidence_id')
                    row = self.index.manifest.get(eid)
                    if not row:
                        rejected.append('unknown_evidence'); continue
                    ok, reason = self.index.ingest_candidate(fact,row,self.index.documents[eid],'investigator',
                                                             case['audit_at'],aliases,mode)
                    accepted += ok
                    if not ok:
                        rejected.append(reason)
                override = None
                proposal = result.get('intent')
                intent_review = set(diagnostics.get('investigation_reasons',[])) & {'intent_disagreement','unclear_intent'}
                if intent_review and isinstance(proposal,dict) and type(proposal.get('authorized')) is bool and isinstance(proposal.get('quote'),str) and proposal['quote'] and proposal['quote'] in case['request_text']:
                    override = proposal['authorized']
                    positive_intake=(fallback_intent(case['request_text'])[0] is True or
                        ((diagnostics.get('llm_intent') or {}).get('primary') or {}).get('authorized') is True)
                    if override is False and positive_intake and fallback_intent(proposal['quote'])[0] is True:
                        override=None
                        result['rejected_intent']='Negative authorization contradicts its affirmative deletion quote'
                result.update(accepted_facts=accepted,rejected_facts=rejected,intent_accepted=override is not None)
                if accepted or override is not None or authorized is False or diagnostics.get('reviewer_handoff'):
                    self.index.refresh_links()
                    self.workflow = WorkflowAttribution(self.inputs,self.identity,self.index,self.token_owners)
                    updated = self.audit(case,mode,_investigated=True,
                                         intent_override=override if override is not None else s.get('intent_override'),
                                         reviewer_result=diagnostics.get('plan_review'),
                                         tool_budget=max(0,s.get('tool_budget',6)-result.get('tool_calls',0)))
                    result['replanned'] = True
                    updated.diagnostics['investigation_history'] = [result]+updated.diagnostics.get('investigation_history', [])
                    updated.diagnostics['investigation'] = result
                    s["decision"] = updated
                    return
        else:
            diagnostics["investigation"] = {"status": "not_needed" if not _investigated else "already_investigated", "tool_calls": 0}


    def run(self, cases: list[Row], mode: str | None = None) -> list[Decision]:
        return [self.audit(case, mode) for case in cases]

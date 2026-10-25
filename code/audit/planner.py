"""Turn policy assessments of reconstructed observations into ordered findings, remediation and verification steps."""
from __future__ import annotations
from typing import Iterable, TYPE_CHECKING

from collections import defaultdict
from .models import Decision, timestamp
from .policy import OPERATIONS, STATES

if TYPE_CHECKING:
    from .models import Observation, Row
    from .policy import Policy


def step_key(step: dict) -> tuple[int, int, str, str]:
    return (list(OPERATIONS).index(step["phase"]), OPERATIONS[step["phase"]].index(step["operation"]),
            step["system_id"], step["resource_id"])


def ordered_steps(steps: list[dict], dependencies: Iterable = ()) -> list[dict]:
    """Keep canonical ties, but edit downstream records before their sources."""
    ordered = sorted(steps, key=step_key)
    records = [s for s in ordered if s['phase'] == 'REMEDIATION'
               and s['operation'] in {'DELETE_RECORD', 'REDACT_RECORD', 'ANONYMIZE_RECORD'}]
    pending = {(s['system_id'], s['resource_id']): s for s in records}
    before = defaultdict(set)
    for downstream, source in dependencies:
        downstream, source = tuple(downstream), tuple(source)
        if downstream in pending and source in pending and downstream != source:
            before[source].add(downstream)
    result = []
    while pending:
        ready = [key for key in pending if not before[key] & pending.keys()]
        if not ready:
            raise ValueError('Cyclic remediation dependencies')
        key = min(ready, key=lambda key: step_key(pending[key]))
        result.append(pending.pop(key))
    replacements = iter(result)
    return [next(replacements) if s in records else s for s in ordered]


def plan(case: Row, observations: list[Observation], policy: Policy, diagnostics: dict,
         verification_obligations: Iterable[tuple[tuple[str, str], str]] = (),
         dependencies: Iterable = ()) -> Decision:
    groups = defaultdict(list)
    for observation in observations:
        groups[observation.key].append(observation)
    findings, remediations, verifications = [], [], []
    violations = False
    diagnostics["policy_assessments"] = []
    for key, copies in sorted(groups.items()):
        assessed = [(o, policy.assess(o, case.get("audit_at"))) for o in copies]
        for obs, assessment in assessed:
            diagnostics["policy_assessments"].append({"system_id":obs.system_id,"resource_id":obs.resource_id,
                "category":obs.category,"state":obs.state,"copy":obs.copy,"evidence_id":obs.evidence_id,
                "violation":assessment[0],"remedy":assessment[2],"verify":assessment[3],
                "retention_until":obs.data.get("retention_until"),"legal_hold_active":obs.data.get("legal_hold_active")})
        for obs, (_, _, _, _, issues) in assessed:
            diagnostics["uncertainty"].extend(issues)
        bad = [(o, result) for o, result in assessed if result[0] is True]
        unknown = [(o, result) for o, result in assessed if result[0] is None or o.state == "UNKNOWN"]
        if unknown:
            diagnostics["uncertainty"].append("policy_or_state_unknown:" + "/".join(key))
        # Prefer a current detailed readback over an older snapshot for equivalent facts.
        source, result = max(bad or assessed, key=lambda pair: (timestamp(pair[0].observed_at), pair[0].quality,
            pair[0].evidence_id, pair[0].copy, pair[0].location))
        violation, finding, remedy, verify, _ = result
        if bad:
            violations = True
            if finding and source.state != "UNKNOWN":
                findings.append(make_step("FINDING", key, finding, source.evidence_id))
            if remedy:
                remediations.append(make_step("REMEDIATION", key, remedy))
            elif violation:
                diagnostics["uncertainty"].append("retained_record_missing_no_allowed_remedy:" + "/".join(key))
        if verify and (bad or not any(o.state == "UNKNOWN" for o, _ in assessed)):
            verifications.append(make_step("VERIFICATION", key, verify, source.evidence_id))
    # Uncertainty is an investigation signal, never evidence of a policy violation.
    # Empty-evidence completion is a status convention, not proof of exhaustive deletion.
    status = "INCOMPLETE" if violations else "COMPLETE"
    diagnostics["status_basis"] = ("observed_policy_violation" if violations else
        "no_observed_violation_no_verification" if not verifications else "no_observed_violation_with_verification")
    if status == "INCOMPLETE":
        # Future retained-record checks do not assert a current state. The ID and
        # category must already have a grounded ownership link; never infer IDs.
        verified = {(v["system_id"], v["resource_id"]) for v in verifications}
        for key, category in verification_obligations:
            rule = policy.rules.get(category, {})
            if rule.get("required_action") == "RETAIN" and category != "BACKUP_ARCHIVE" and key not in verified:
                verifications.append(make_step("VERIFICATION", key, "VERIFY_RECORD_PRESENT"))
                verified.add(key)
                diagnostics.setdefault("future_retention_checks", []).append("/".join(key))
        for item in verifications:
            item["evidence_id"] = ""
    steps = (findings + remediations + verifications) if status == "INCOMPLETE" else verifications
    dependencies = list(dependencies)
    if dependencies:
        diagnostics['remediation_dependencies'] = dependencies
    steps = ordered_steps(steps, dependencies)
    for n, item in enumerate(steps, 1):
        item["step_no"] = n
    diagnostics["uncertainty"] = sorted(set(diagnostics["uncertainty"]))
    diagnostics["has_violation"] = violations
    # The engine separates semantic review from bounded missing-evidence retrieval.
    diagnostics["needs_investigation"] = False
    return Decision(case["case_id"], status, steps, diagnostics)


def make_step(phase: str, key: tuple[str, str], operation: str, evidence_id: str = "") -> dict:
    return {"step_no": 0, "phase": phase, "system_id": key[0], "resource_id": key[1],
            "operation": operation, "state": STATES[operation], "evidence_id": evidence_id}

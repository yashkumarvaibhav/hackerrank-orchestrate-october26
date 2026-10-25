"""Validate every decision against the output contract and write output.csv in input order."""
from __future__ import annotations
from typing import TYPE_CHECKING

import csv
import json
from pathlib import Path
from .models import timestamp
from .planner import ordered_steps
from .policy import STATES, OPERATIONS

if TYPE_CHECKING:
    from .models import Decision, Row

FIELDS = ["case_id", "deletion_status", "steps_json"]
STEP_FIELDS = {"step_no", "phase", "system_id", "resource_id", "operation", "state", "evidence_id"}


def numeric_case_key(value: str) -> int:
    return int(value.rsplit("_", 1)[1])


def validate(decision: Decision, case: Row, citation_times: dict[str, str]) -> None:
    if decision.deletion_status not in {"COMPLETE", "INCOMPLETE", "NOT_APPLICABLE"}:
        raise ValueError("Invalid status")
    if decision.deletion_status == "NOT_APPLICABLE" and decision.steps:
        raise ValueError("Nondeletion must have empty steps")
    if decision.deletion_status == "COMPLETE" and decision.diagnostics.get("authorization_resolved") is False:
        raise ValueError("Complete requires resolved deletion authorization")
    if decision.deletion_status == "COMPLETE" and decision.diagnostics.get("has_violation"):
        raise ValueError("Complete cannot have an observed policy violation")
    if decision.steps != ordered_steps(decision.steps, decision.diagnostics.get('remediation_dependencies', ())):
        raise ValueError("Invalid step ordering")
    for n, item in enumerate(decision.steps, 1):
        if set(item) != STEP_FIELDS or item["step_no"] != n:
            raise ValueError("Invalid step fields or numbering")
        if item["operation"] not in OPERATIONS[item["phase"]] or STATES[item["operation"]] != item["state"]:
            raise ValueError("Invalid operation or state")
        needs_citation = item["phase"] == "FINDING" or decision.deletion_status == "COMPLETE"
        if decision.deletion_status == "COMPLETE" and item["phase"] != "VERIFICATION":
            raise ValueError("Complete may only verify")
        if needs_citation:
            if not item["evidence_id"] or item["evidence_id"] not in citation_times:
                raise ValueError("Missing or unknown citation")
            if timestamp(citation_times[item["evidence_id"]]) > timestamp(case["audit_at"]):
                raise ValueError("Post-cutoff citation")
        elif item["evidence_id"]:
            raise ValueError("Future work must have empty citation")


def write_output(path: str | Path, decisions: list[Decision], cases: list[Row],
                 citation_times: dict[str, str]) -> None:
    by_case = {c["case_id"]: c for c in cases}
    if len(decisions) != len(cases) or {d.case_id for d in decisions} != set(by_case):
        raise ValueError("Missing, duplicate, or extra cases")
    for decision in decisions:
        validate(decision, by_case[decision.case_id], citation_times)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        decisions_by_id = {d.case_id:d for d in decisions}
        for case in cases:
            d = decisions_by_id[case["case_id"]]
            writer.writerow({"case_id": d.case_id, "deletion_status": d.deletion_status,
                "steps_json": json.dumps(d.steps, ensure_ascii=False, separators=(",", ":"))})
    temporary.replace(path)

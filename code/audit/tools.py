"""Read-only participant-data tools shared by reviewer and investigator.

All strings are limited to 500 characters. Unknown tools, missing/extra arguments
and invalid types return an error object. Callers enforce dispatch budgets (one by default, at most two
reviewer; three review-only or six general investigator) and may truncate serialized results to max_tool_chars.
An empty/truncated result is a coverage limit, never proof of absence. No tool
executes SQL, writes files, changes records, accesses arbitrary paths or browses.
"""
from __future__ import annotations
from typing import Any, TYPE_CHECKING

from .models import timestamp

if TYPE_CHECKING:
    from .engine import AuditEngine
    from .models import Row


class AuditTools:
    def __init__(self, engine: AuditEngine, case: Row, aliases: set[str], keys: set[tuple[str, str]],
                 mode: str, dispatch_budget: int = 6) -> None:
        self.engine, self.case = engine, case
        self.aliases, self.keys, self.mode = aliases, keys, mode
        self.dispatch_budget = max(0,min(6,dispatch_budget))

    @staticmethod
    def schemas() -> list[dict]:
        specs = [
            ("resolve_identity",
             "Use to anchor this case or inspect alias ambiguity; no arguments. Returns user_id (or null), sorted typed current/historical aliases and issues from participant identity/audit tables. Strict mode bounds identity history by audit_at; relaxed mode can use later ownership information only. Identity resolution never establishes resource state or deletion authorization. Unresolved/ambiguous aliases must not be guessed.", {}),
            ("list_resources",
             "Use to enumerate this case's currently attributed resources before selecting a readback. No arguments. Returns resources: sorted {system_id,resource_id} pairs, at most 100, from the current alias/workflow attribution and conflict checks. Ownership follows strict/relaxed mode at audit_at; later relaxed links do not prove earlier state. This is a bounded candidate list, not proof that all copies were found or deleted.", {}),
            ("get_resource",
             "Use to inspect evidence for an exact attributed resource. Returns observations: at most 100 raw observations with system/resource, category, state, evidence_id, observed_at, captured_at, copy, location, subject_tokens, quality and data. Both observed_at and captured_at must be <= audit_at in every mode. Results can include older states, independent copies or conflicting subjects; code reconstructs the final state. Unattributed keys return error; empty is not absence.",
             {"system_id": {"type": "string", "maxLength":500, "description":"Exact logical service ID from list_resources; must pair with resource_id."},
              "resource_id": {"type": "string", "maxLength":500, "description":"Exact participant resource ID already attributed to this case; never derive it from an ID suffix."}}),
            ("search_evidence",
             "Use for exact known alias/resource lookup in extracted participant files. Returns a list of {evidence_id,excerpt,captured_at,use}; case-insensitive literal substring search, first match per document, at most about 720 characters per excerpt. limit applies before cutoff filtering, so fewer hits may return. Strict excludes future captures; relaxed marks them ownership_only (reviewer filters those). Other hits still need an internal timestamp <= audit_at for state. Not semantic search, a full-file reader or exhaustive absence proof.",
             {"query": {"type": "string", "maxLength":500, "description":"Nonempty literal known email/user ID/phone/hash/resource ID; no regex, SQL or arbitrary file path."},
              "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default":10, "description":"Maximum matching documents before time filtering, 1-20; defaults to 10. One excerpt per document."}}),
            ("read_knowledge",
             "Use for policy interpretation or ordering concepts; start with topic=index to discover allowlisted IDs. Returns topic, type, sources, content, authoritative_rules and use; unknown topics return error. Rules are checked against deletion_rules.csv. Notes are general interpretation, never case ownership/state evidence or proof of a retention condition at audit_at. No arbitrary paths or external retrieval. Caller may truncate large notes.",
             {"topic": {"type": "string", "maxLength":500, "description":"Allowlisted note ID, e.g. index, account-tombstones or rule_01; no path or .md suffix."}}),
            ("get_policy",
             "Use to check the authoritative treatment/conditions for an observation category before flagging a policy mismatch. Returns that category's original deletion_rules.csv row (rule_id, data_category, required_action and supplied condition fields), or error for unknown category. This is a static rule lookup, not a case assessment: evaluate dates/holds at audit_at using eligible evidence. It never proves retention applies, changes state or authorizes deleting retained data.",
             {"category": {"type": "string", "maxLength":500, "description":"Exact data_category from an observation or CSV, e.g. USER_PROFILE or ACCOUNT_TOMBSTONE; case-sensitive."}}),
        ]
        return [{"type": "function", "function": {"name": name, "description": description,
            "parameters": {"type": "object", "properties": properties, "additionalProperties": False,
                           "required": [k for k in properties if k != "limit"]}}}
            for name, description, properties in specs]

    def dispatch(self, name: str, arguments: Any) -> dict | list:
        """Validate the allowlisted call, then return bounded read-only data.

        State reads enforce both timestamps in strict and relaxed modes. Search
        intentionally exposes future ownership-only hits in relaxed mode; callers
        must not use those as state/citations. Reviewer additionally removes them.
        """
        allowed = {s["function"]["name"]: s["function"]["parameters"] for s in self.schemas()}
        if name not in allowed:
            return {"error": "Unknown tool"}
        if not isinstance(arguments, dict):
            return {"error": "Arguments must be an object"}
        schema = allowed[name]
        if set(arguments) - set(schema["properties"]) or set(schema["required"]) - set(arguments):
            return {"error": "Unexpected or missing arguments"}
        for key, value in arguments.items():
            kind = schema["properties"][key]["type"]
            if kind == "string" and (not isinstance(value, str) or len(value) > 500):
                return {"error": "Invalid string argument"}
            if kind == "integer" and (type(value) is not int or not 1 <= value <= 20):
                return {"error": "Invalid limit"}
        if name == "resolve_identity":
            user, aliases, issues = self.engine.identity.resolve(self.case["email"], self.case["audit_at"], self.mode)
            return {"user_id": user, "aliases": sorted(aliases), "issues": issues}
        if name == "list_resources":
            return {"resources": [{"system_id": k[0], "resource_id": k[1]} for k in sorted(self.keys)][:100]}
        if name == "read_knowledge":
            from .knowledge import KnowledgeBundle
            if not hasattr(self, "_knowledge"):
                self._knowledge = KnowledgeBundle(self.engine.config.root / "code/knowledge",
                                                  self.engine.inputs["deletion_rules"])
            return self._knowledge.read(arguments["topic"])
        if name == "get_policy":
            return self.engine.policy.rules.get(arguments["category"], {"error": "Unknown category"})
        if name == "get_resource":
            key = arguments["system_id"], arguments["resource_id"]
            if key not in self.keys:
                return {"error": "Resource not attributed to this subject"}
            return {"observations": [o.public() for o in self.engine.index.by_resource.get(key, []) if o.eligible(self.case["audit_at"])][:100]}
        if name == "search_evidence":
            if not arguments["query"].strip():
                return {"error": "Empty query"}
            results = self.engine.index.search(arguments["query"], arguments.get("limit", 10))
            filtered = []
            for hit in results:
                at = self.engine.citation_times[hit["evidence_id"]]
                future = timestamp(at) > timestamp(self.case["audit_at"])
                if future and self.mode == "strict":
                    continue
                filtered.append({**hit, "captured_at": at, "use": "ownership_only" if future else "inspect_internal_timestamp_before_state_use"})
            return filtered

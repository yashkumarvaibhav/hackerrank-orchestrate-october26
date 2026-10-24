"""Read-only, bounded tool surface for the future uncertain-case investigator."""
from .models import timestamp


class AuditTools:
    def __init__(self, engine, case, aliases, keys, mode):
        self.engine, self.case = engine, case
        self.aliases, self.keys, self.mode = aliases, keys, mode

    @staticmethod
    def schemas():
        specs = [
            ("resolve_identity", "Get this request's resolved user and aliases", {}),
            ("list_resources", "List resources attributed to this subject", {}),
            ("get_resource", "Read eligible observations for a subject resource", {"system_id": {"type": "string"}, "resource_id": {"type": "string"}}),
            ("search_evidence", "Search participant evidence; later passages are ownership-only", {"query": {"type": "string"}, "limit": {"type": "integer", "minimum": 1, "maximum": 20}}),
            ("read_knowledge", "Read a source-linked policy concept by topic ID (index lists topics). Interpretation only, never case evidence; get_policy reads the authoritative CSV rule.", {"topic": {"type": "string"}}),
            ("get_policy", "Read the supplied category rule", {"category": {"type": "string"}}),
        ]
        return [{"type": "function", "function": {"name": name, "description": description,
            "parameters": {"type": "object", "properties": properties, "additionalProperties": False,
                           "required": [k for k in properties if k != "limit"]}}}
            for name, description, properties in specs]

    def dispatch(self, name, arguments):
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

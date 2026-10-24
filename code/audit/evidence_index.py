"""Normalize participant artifacts into observations, ownership links, and scopes."""
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import re
import sqlite3
import subprocess
from .loaders import evidence_path
from .models import Observation, Link, tokens, RESOURCE, timestamp
from .state import infer_state

SYSTEM_CATEGORY = {
    "account_service": "USER_PROFILE", "search_service": "SEARCH_INDEX_ENTRY",
    "analytics_platform": "ANALYTICS_PROFILE", "support_platform": "SUPPORT_MESSAGE",
    "integration_service": "DATA_FLOW", "backup_service": "BACKUP_ARCHIVE",
    "export_service": "USER_EXPORT", "security_service": "SECURITY_AUDIT_LOG",
    "identity_service": "ACCOUNT_TOMBSTONE", "marketing_platform": "MARKETING_PROFILE",
    "object_storage": "SUPPORT_ATTACHMENT", "email_delivery_service": "EMAIL_DELIVERY_LOG",
}
PREFIX_SYSTEM = {"account": "account_service", "search": "search_service", "analytics": "analytics_platform",
    "support": "support_platform", "data_flow": "integration_service", "backup": "backup_service",
    "export": "export_service", "audit_record": "security_service", "tombstone": "identity_service",
    "marketing": "marketing_platform", "object": "object_storage", "delivery_log": "email_delivery_service",
    "cache": "cache_service", "telemetry": "analytics_platform", "legal_hold": "legal_service"}


def resource_system(resource):
    return PREFIX_SYSTEM.get(resource.rsplit("_", 1)[0], "unknown_service")


def category_for(system, collection="", data=None):
    data = data or {}
    if data.get("record_type"):
        return data["record_type"]
    text = (collection + " " + data.get("event", "")).lower()
    if "attachment" in text:
        return "SUPPORT_ATTACHMENT"
    if "contact_" in text or "secondary_identifier" in text:
        return "SECONDARY_IDENTIFIER"
    if "deleted_customer" in text:
        return "ACCOUNT_TOMBSTONE"
    return SYSTEM_CATEGORY.get(system, "UNKNOWN")


def flatten_record(data):
    result = dict(data)
    for field in ("document", "profile"):
        if isinstance(data.get(field), dict):
            result.update(data[field])
    return result


class EvidenceIndex:
    def __init__(self, config, inputs, llm, identity=None):
        self.config = config
        self.identity = identity
        self.semantic_diagnostics = []
        self.by_resource = defaultdict(list)
        self.links = []
        self.scopes = []
        self.documents = {}
        self.edges = []
        self.artifact_pending = []
        self.extraction_errors = []
        self.manifest = {r["file_id"]: r for r in inputs["evidence_files"]}
        for row in inputs["evidence_files"]:
            path = evidence_path(config.dataset, row["file_path"])
            try:
                if path.suffix == ".json":
                    self._json(json.loads(path.read_text()), row)
                elif path.suffix == ".sql":
                    self._sql(path, row)
                elif path.suffix == ".log":
                    self._log(path.read_text(), row)
                elif path.suffix == ".txt":
                    self._text(path.read_text(), row)
                elif path.suffix in {".pdf", ".png"}:
                    text = self._extract_text(path)
                    self.documents[row["file_id"]] = text
                    result = llm.read_artifact(path, row, text)
                    if config.live:
                        for page in result:
                            accepted = 0
                            for fact in page['facts']:
                                from .semantic import artifact_context
                                fact = artifact_context(fact,text)
                                errors = []
                                for check in page['texts']:
                                    valid, reason = self.ingest_candidate(fact, row, check, f"page:{page['page']}")
                                    if valid:
                                        accepted += 1
                                        break
                                    errors.append(reason)
                                if errors and not valid:
                                    self.semantic_diagnostics.append({'file_id':row['file_id'], 'page':page['page'],
                                        'accepted':False, 'reason':errors[0], 'resource_id':fact.get('resource_id') if isinstance(fact,dict) else None})
                            self.semantic_diagnostics.append({'file_id':row['file_id'],'page':page['page'],
                                'accepted_facts':accepted,'candidate_facts':len(page['facts']),'finish_reason':page['finish_reason'], 'invalid_shape':page.get('invalid_shape',False)})
                            if accepted < len(page['facts']) or page['finish_reason'] == 'length' or page.get('invalid_shape') or (not accepted and any(RESOURCE.search(t) for t in page['texts'])):
                                self.artifact_pending.append(row['file_id'])
                    else:
                        self.artifact_pending.append(row['file_id'])
            except (ValueError, OSError, sqlite3.Error, subprocess.SubprocessError) as exc:
                if config.live and path.suffix in {".pdf", ".png"}:
                    raise
                self.extraction_errors.append({"file_id": row["file_id"], "error": type(exc).__name__ + ": " + str(exc)})
        for activity in inputs["system_activity"]:
            values = tokens(activity["details"])
            if values:
                key = (activity["target_system"], activity["resource_id"])
                self.links.append(Link(key, values, activity["event_time"], activity["event_time"],
                    activity["activity_id"], "system_activity.csv:" + activity["activity_id"]))
        self.refresh_links()

    def refresh_links(self):
        self._link_lookup = defaultdict(list)
        self.resource_links = defaultdict(list)
        for link in self.links:
            self.resource_links[link.key].append(link)
            for token in link.subject_tokens:
                self._link_lookup[token].append(link)

    def ingest_candidate(self, fact, row, text, location, cutoff=None, aliases=None, mode='strict'):
        from .semantic import validated_fact
        valid, reason = validated_fact(fact, text, row, self.identity, cutoff, aliases, mode)
        if not valid:
            return False, reason
        system = resource_system(valid['resource_id'])
        if system == 'unknown_service':
            return False, 'unknown_system'
        at, subjects = valid['observed_at'], valid['subjects']
        if location == 'investigator' and valid['kind'] == 'observation':
            suffix = Path(row.get('file_path','')).suffix
            if suffix == '.log' and not fact.get('observed_at'):
                return False, 'log_observation_requires_event_time'
            if suffix in {'.json','.sql'}:
                existing = [o for o in self.by_resource.get((system,valid['resource_id']),[])
                    if o.evidence_id == row['file_id'] and o.category == valid['category'] and o.state == valid['state']
                    and (cutoff is None or o.eligible(cutoff))]
                if not existing:
                    return False, 'structured_state_not_corroborated'
                at = max(existing,key=lambda o:timestamp(o.observed_at)).observed_at
        if valid['kind'] == 'ownership':
            link = Link((system,valid['resource_id']),subjects,at,row['captured_at'],row['file_id'],location)
            if link not in self.links:
                self.links.append(link)
        else:
            self.add(valid['data'],system,valid['category'],row,location,at=at,state=valid['state'],subject=subjects)
        return True, None

    def _extract_text(self, path):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        target = self.config.cache_dir / "extracted" / (digest + ".txt")
        if target.exists():
            return target.read_text()
        command = ["pdftotext", "-layout", str(path), "-"] if path.suffix == ".pdf" else ["tesseract", str(path), "stdout"]
        run = subprocess.run(command, check=True, capture_output=True, text=True, timeout=90)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(run.stdout, encoding="utf8")
        return run.stdout

    def add(self, data, system, category, row, location, copy="service", at=None, state=None, subject=None):
        data = flatten_record(data)
        resource = data.get("resource_id")
        if not resource:
            return
        supplied_at = at
        at = at or data.get("observed_at") or data.get("recorded_at") or data.get("updated_at") or row["captured_at"]
        # 'updated_at' is a row-write time; a snapshot proves it was present at capture.
        if supplied_at is None and "observed_at" not in data and "recorded_at" not in data and not location.startswith("line:"):
            at = row["captured_at"]
        values = tokens(json.dumps(data, ensure_ascii=False)) | (subject or set())
        obs = Observation(system, resource, category, state or infer_state(category, data), row["file_id"], at,
            row["captured_at"], location, copy, data, values)
        self.by_resource[obs.key].append(obs)
        if values:
            self.links.append(Link(obs.key, values, at, row["captured_at"], row["file_id"], location))
        source = data.get("source_resource_id")
        if source:
            self.edges.append((obs.key, (resource_system(source), source), at, row["captured_at"], row["file_id"]))

    def scope(self, system, category, ids, row, location, copy="service", observed_at=None, subject_tokens=None):
        self.scopes.append({"system": system, "category": category, "resource_ids": set(ids),
            "captured_at": row["captured_at"], "observed_at": observed_at or row["captured_at"],
            "evidence_id": row["file_id"], "location": location, "copy": copy, "subject_tokens": subject_tokens})

    def _json(self, doc, row):
        self.documents[row["file_id"]] = json.dumps(doc, ensure_ascii=False)
        if "snapshots" in doc:
            for i, snap in enumerate(doc["snapshots"]):
                system, collection = snap["data_store"], snap["collection"]
                rs = snap["records"]
                cat = category_for(system, collection)
                # Nonempty business bundles may be partial: don't infer global absence.
                if not rs:
                    self.scope(system, cat, [], row, f"snapshots/{i}/{collection}", observed_at=snap.get("captured_at"), subject_tokens=tokens(json.dumps(doc)))
                for j, record in enumerate(rs):
                    self.add(record, system, cat, row, f"snapshots/{i}/records/{j}", at=snap.get("captured_at"))
        elif "service_exports" in doc:
            for system, collections in doc["service_exports"].items():
                for collection, rs in collections.items():
                    for i, record in enumerate(rs):
                        self.add(record, system, category_for(system, collection, record), row, f"service_exports/{system}/{collection}/{i}")
        elif "records" in doc:
            for i, record in enumerate(doc["records"]):
                system = record.get("system") or doc.get("source")
                if system == "analytics_identity_store":
                    system = "analytics_platform"
                elif system == "user_export_store":
                    system = "export_service"
                if system not in SYSTEM_CATEGORY:
                    system = resource_system(record.get("resource_id", "unknown_0"))
                self.add(record, system, category_for(system, doc.get("collection", ""), record), row, f"records/{i}")

    def _sql(self, path, row):
        text = path.read_text()
        self.documents[row["file_id"]] = text
        connection = sqlite3.connect(":memory:")
        try:
            # No ATTACH, filesystem extensions, or unexpected side effects in evidence SQL.
            def authorize(action, a, b, db, trigger):
                if action in {sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH}:
                    return sqlite3.SQLITE_DENY
                if action == sqlite3.SQLITE_PRAGMA and a != "foreign_keys":
                    return sqlite3.SQLITE_DENY
                if action == sqlite3.SQLITE_FUNCTION and b == "load_extension":
                    return sqlite3.SQLITE_DENY
                return sqlite3.SQLITE_OK
            connection.set_authorizer(authorize)
            connection.executescript(text)
            connection.row_factory = sqlite3.Row
            tables = [r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")]
            for table in tables:
                if table == "snapshot_scope":
                    continue
                safe_table = '"' + table.replace('"', '""') + '"'
                records = [dict(r) for r in connection.execute("SELECT * FROM " + safe_table)]
                copy = "service" if "inventory" in path.name or table.endswith("_primary") else table
                # Typed tables advertise the service even when captured empty.
                typed = {"customer_profiles": "account_service", "customer_search_documents": "search_service",
                    "customer_analytics_profiles": "analytics_platform", "support_records": "support_platform",
                    "customer_exports": "export_service", "connector_subscriptions": "integration_service",
                    "backup_restore_entries": "backup_service", "security_audit_records": "security_service"}
                if table in typed:
                    sys = typed[table]
                    self.scope(sys, category_for(sys, table), [r["resource_id"] for r in records], row, table, copy)
                elif table.startswith("customer_profiles"):
                    self.scope("account_service", "USER_PROFILE", [r["resource_id"] for r in records], row, table, copy)
                for i, record in enumerate(records):
                    if "record_json" in record:
                        system = record["origin_system"]
                        collection = record["collection_name"]
                        record = json.loads(record["record_json"])
                    else:
                        system = typed.get(table) or resource_system(record.get("resource_id", "unknown_0"))
                        collection = table
                    self.add(record, system, category_for(system, collection, record), row, table + f"/{i}", copy)
        finally:
            connection.close()

    @staticmethod
    def parse_log(line):
        if not re.match(r"\d{4}-\d\d-\d\dT", line):
            return None
        at, body = line.split(" ", 1)
        data = {}
        if body.startswith("{"):
            data = json.loads(body)
        else:
            if " message=" in body:
                prefix, message = body.split(" message=", 1)
                body = prefix + " " + message.strip('"').replace('\\"', '"')
            for m in re.finditer(r'(\w+)=(?:"([^"\n]*)"|([^\s]+))', body):
                data[m[1]] = m[2] if m[2] is not None else m[3]
            if " | " in body:
                parts = body.split(" | ")
                if len(parts) >= 5:
                    data.update(service=parts[1], trace_id=parts[2], event=parts[3])
            m = re.match(r"\[\w+\] \[([^]]+)\] \[([^]]+)\] (\w+):", body)
            if m:
                data.update(service=m[1], trace_id=m[2], event=m[3])
            m = re.match(r"<\d+>1 \S+ (\S+) (\S+) - -", body)
            if m:
                data.update(service=m[1], trace_id=m[2])
        data["service"] = data.get("system", data.get("service", data.get("function", "unknown_service")))
        data["trace_id"] = data.get("trace_id", data.get("requestId", ""))
        return at, data

    def _log(self, text, row):
        self.documents[row["file_id"]] = text
        traces = defaultdict(set)
        parsed = []
        for no, line in enumerate(text.splitlines(), 1):
            result = self.parse_log(line)
            if not result:
                continue
            at, data = result
            key = (data["service"], data.get("instance", ""), data["trace_id"])
            if data["trace_id"]:
                traces[key] |= tokens(json.dumps(data))
            parsed.append((no, at, data, key))
        for no, at, data, key in parsed:
            event = data.get("event", "")
            # Auxiliary retries, starts, operation claims and errors aren't state proof.
            if not data.get("resource_id") or not any(s in event for s in ("completed", "scan", "heartbeat", "config_loaded", "record_lookup", "profile_read", "message_read", "restore_candidate")):
                continue
            if event.endswith("_started") or event in {"thumbnail_failed", "deletion_marker_check"}:
                continue
            system = data["service"]
            if system == "support_replica":
                system = "support_platform"
            if system not in SYSTEM_CATEGORY:
                system = resource_system(data["resource_id"])
            self.add(data, system, category_for(system, "", data), row, f"line:{no}", at=at, subject=traces[key] if data["trace_id"] else set())

    def _text(self, text, row):
        self.documents[row["file_id"]] = text
        for no, line in enumerate(text.splitlines(), 1):
            parts = [p.strip() for p in line.removeprefix("- ").split("|")]
            if len(parts) != 6:
                continue
            at, sys, rid, cat, result, subject = parts
            self.add({"resource_id": rid, "record_type": cat, "result": result, "subject_reference": subject},
                sys, cat, row, f"line:{no}", at=at)

    def resources_for(self, aliases, cutoff, mode):
        keys, sources = set(), defaultdict(list)
        for alias in aliases:
            for link in self._link_lookup.get(alias, []):
                if link.eligible(cutoff, mode):
                    keys.add(link.key)
                    sources[link.key].append({"evidence_id": link.evidence_id, "observed_at": link.observed_at,
                        "captured_at": link.captured_at, "location": link.location})
        changed = True
        while changed:
            changed = False
            for downstream, source, at, captured, eid in self.edges:
                if mode == "strict" and (timestamp(at) > timestamp(cutoff) or timestamp(captured) > timestamp(cutoff)):
                    continue
                if downstream in keys or source in keys:
                    for key in (downstream, source):
                        if key not in keys:
                            changed = True
                            keys.add(key)
                            sources[key].append({"evidence_id": eid, "observed_at": at, "captured_at": captured, "location": "source_resource_id"})
        return keys, sources

    def search(self, query, limit=10):
        needle = query.lower()
        return [{"evidence_id": eid, "excerpt": text[max(0, text.lower().find(needle)-120):text.lower().find(needle)+600]}
            for eid, text in self.documents.items() if needle in text.lower()][:min(limit, 100)]

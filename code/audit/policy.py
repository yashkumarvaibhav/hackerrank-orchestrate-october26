"""Policy is data-driven; model output never chooses operations or final status."""

OPERATIONS = {
    "FINDING": ["REPORT_REMAINING_RECORD", "REPORT_EXPOSED_PII", "REPORT_ACTIVE_DATA_FLOW", "REPORT_RESTORE_RISK"],
    "REMEDIATION": ["DISABLE_DATA_FLOW", "BLOCK_RESTORE", "DELETE_RECORD", "REDACT_RECORD", "ANONYMIZE_RECORD"],
    "VERIFICATION": ["VERIFY_RECORD_ABSENT", "VERIFY_RECORD_PRESENT", "VERIFY_RECORD_REDACTED", "VERIFY_RECORD_ANONYMIZED", "VERIFY_DATA_FLOW_DISABLED", "VERIFY_RESTORE_BLOCKED"],
}
STATES = {
    "REPORT_REMAINING_RECORD": "PRESENT", "REPORT_EXPOSED_PII": "PRESENT",
    "REPORT_ACTIVE_DATA_FLOW": "ACTIVE", "REPORT_RESTORE_RISK": "ACTIVE",
    "DISABLE_DATA_FLOW": "DISABLED", "BLOCK_RESTORE": "BLOCKED", "DELETE_RECORD": "ABSENT",
    "REDACT_RECORD": "REDACTED", "ANONYMIZE_RECORD": "ANONYMIZED",
    "VERIFY_RECORD_ABSENT": "ABSENT", "VERIFY_RECORD_PRESENT": "PRESENT",
    "VERIFY_RECORD_REDACTED": "REDACTED", "VERIFY_RECORD_ANONYMIZED": "ANONYMIZED",
    "VERIFY_DATA_FLOW_DISABLED": "DISABLED", "VERIFY_RESTORE_BLOCKED": "BLOCKED",
}


class Policy:
    def __init__(self, rules):
        self.rules = {r["data_category"]: r for r in rules}

    def assess(self, observation):
        cat, state = observation.category, observation.state
        uncertainty = []
        if state == "UNKNOWN":
            return None, None, None, None, ["state_unknown:" + observation.resource_id]
        if cat == "DATA_FLOW":
            return state != "DISABLED", "REPORT_ACTIVE_DATA_FLOW", "DISABLE_DATA_FLOW", "VERIFY_DATA_FLOW_DISABLED", uncertainty
        rule = self.rules.get(cat)
        if not rule:
            return None, None, None, None, ["unknown_category:" + cat]
        action = rule["required_action"]
        if cat == "BACKUP_ARCHIVE":
            return state != "BLOCKED", "REPORT_RESTORE_RISK", "BLOCK_RESTORE", "VERIFY_RESTORE_BLOCKED", uncertainty
        if action == "DELETE":
            return state != "ABSENT", "REPORT_REMAINING_RECORD", "DELETE_RECORD", "VERIFY_RECORD_ABSENT", uncertainty
        if action == "REDACT":
            if cat == "SUPPORT_MESSAGE" and "shared_context" not in observation.data:
                uncertainty.append("policy_condition_unconfirmed:shared_support_context")
            return state != "REDACTED", "REPORT_EXPOSED_PII", "REDACT_RECORD", "VERIFY_RECORD_REDACTED", uncertainty
        if action == "ANONYMIZE":
            return state != "ANONYMIZED", "REPORT_EXPOSED_PII", "ANONYMIZE_RECORD", "VERIFY_RECORD_ANONYMIZED", uncertainty
        if action == "RETAIN":
            if cat == "SECURITY_AUDIT_LOG" and not observation.data.get("retention_until"):
                uncertainty.append("policy_condition_unconfirmed:retention_period")
            if cat == "LEGAL_HOLD_RECORD" and not observation.data.get("legal_hold_active"):
                uncertainty.append("policy_condition_unconfirmed:legal_hold")
            return state == "ABSENT", None, None, "VERIFY_RECORD_PRESENT", uncertainty
        return None, None, None, None, ["unknown_action:" + action]

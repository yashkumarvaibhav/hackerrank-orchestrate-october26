---
type: "policy_rule"
sources: ["dataset/deletion_rules.csv#rule_11"]
rule: {"rule_id": "rule_11", "data_category": "EMAIL_DELIVERY_LOG", "condition": "Log contains a user email address", "required_action": "REDACT"}
---
# Email delivery log

Preserve the allowed record context and remove prohibited identifying fields, including identifiers in free text. Verify the retained record has the required redaction.

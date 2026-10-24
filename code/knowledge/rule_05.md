---
type: "policy_rule"
sources: ["dataset/deletion_rules.csv#rule_05"]
rule: {"rule_id": "rule_05", "data_category": "SUPPORT_MESSAGE", "condition": "Conversation contains shared customer, agent, or order context that must be retained", "required_action": "REDACT"}
---
# Support message

Preserve the allowed record context and remove prohibited identifying fields, including identifiers in free text. Verify the retained record has the required redaction.

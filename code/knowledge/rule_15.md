---
type: "policy_rule"
sources: ["dataset/deletion_rules.csv#rule_15"]
rule: {"rule_id": "rule_15", "data_category": "ACCOUNT_TOMBSTONE", "condition": "Account is deleted and only a stable internal user_id is needed to preserve references to retained records", "required_action": "REDACT"}
---
# Account tombstone

Preserve the allowed record context and remove prohibited identifying fields, including identifiers in free text. Verify the retained record has the required redaction. Preserve the stable internal user reference while removing direct identifiers. See [account tombstones](account-tombstones.md).

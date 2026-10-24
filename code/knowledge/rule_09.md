---
type: "policy_rule"
sources: ["dataset/deletion_rules.csv#rule_09"]
rule: {"rule_id": "rule_09", "data_category": "USER_EXPORT", "condition": "Always", "required_action": "DELETE"}
---
# User export

Remove the whole subject record and independently inspect every attributed copy. A successful delete event is a claim; use a readback or eligible snapshot for absence.

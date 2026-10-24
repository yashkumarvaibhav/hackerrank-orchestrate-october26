---
type: "policy_rule"
sources: ["dataset/deletion_rules.csv#rule_01"]
rule: {"rule_id": "rule_01", "data_category": "USER_PROFILE", "condition": "Always", "required_action": "DELETE"}
---
# User profile

Remove the whole subject record and independently inspect every attributed copy. A successful delete event is a claim; use a readback or eligible snapshot for absence.

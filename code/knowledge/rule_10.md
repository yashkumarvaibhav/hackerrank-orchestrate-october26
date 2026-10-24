---
type: "policy_rule"
sources: ["dataset/deletion_rules.csv#rule_10"]
rule: {"rule_id": "rule_10", "data_category": "MARKETING_PROFILE", "condition": "Always", "required_action": "DELETE"}
---
# Marketing profile

Remove the whole subject record and independently inspect every attributed copy. A successful delete event is a claim; use a readback or eligible snapshot for absence.

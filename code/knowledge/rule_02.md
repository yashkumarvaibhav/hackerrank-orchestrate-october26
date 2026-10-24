---
type: "policy_rule"
sources: ["dataset/deletion_rules.csv#rule_02"]
rule: {"rule_id": "rule_02", "data_category": "SECONDARY_IDENTIFIER", "condition": "Always", "required_action": "DELETE"}
---
# Secondary identifier

Remove the whole subject record and independently inspect every attributed copy. A successful delete event is a claim; use a readback or eligible snapshot for absence.

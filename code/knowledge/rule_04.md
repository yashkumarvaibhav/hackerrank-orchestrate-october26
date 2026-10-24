---
type: "policy_rule"
sources: ["dataset/deletion_rules.csv#rule_04"]
rule: {"rule_id": "rule_04", "data_category": "CACHE_ENTRY", "condition": "Always", "required_action": "DELETE"}
---
# Cache entry

Remove the whole subject record and independently inspect every attributed copy. A successful delete event is a claim; use a readback or eligible snapshot for absence.

---
type: "policy_rule"
sources: ["dataset/deletion_rules.csv#rule_03"]
rule: {"rule_id": "rule_03", "data_category": "SEARCH_INDEX_ENTRY", "condition": "Always", "required_action": "DELETE"}
---
# Search index entry

Remove the whole subject record and independently inspect every attributed copy. A successful delete event is a claim; use a readback or eligible snapshot for absence.

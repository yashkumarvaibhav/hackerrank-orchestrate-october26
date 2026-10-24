---
type: "policy_rule"
sources: ["dataset/deletion_rules.csv#rule_06"]
rule: {"rule_id": "rule_06", "data_category": "SUPPORT_ATTACHMENT", "condition": "Attachment belongs only to the deletion subject", "required_action": "DELETE"}
---
# Support attachment

Remove the whole subject record and independently inspect every attributed copy. A successful delete event is a claim; use a readback or eligible snapshot for absence.

---
type: "policy_rule"
sources: ["dataset/deletion_rules.csv#rule_07"]
rule: {"rule_id": "rule_07", "data_category": "ANALYTICS_PROFILE", "condition": "Record is still attributable to a user", "required_action": "ANONYMIZE"}
---
# Analytics profile

Keep the permitted aggregate or event context only after irreversible unlinking from the subject. A renamed field or reversible pseudonym alone does not prove anonymization.

---
type: "policy_rule"
sources: ["dataset/deletion_rules.csv#rule_08"]
rule: {"rule_id": "rule_08", "data_category": "PRODUCT_TELEMETRY", "condition": "Record is still attributable to a user", "required_action": "ANONYMIZE"}
---
# Product telemetry

Keep the permitted aggregate or event context only after irreversible unlinking from the subject. A renamed field or reversible pseudonym alone does not prove anonymization.

---
type: "policy_rule"
sources: ["dataset/deletion_rules.csv#rule_13"]
rule: {"rule_id": "rule_13", "data_category": "LEGAL_HOLD_RECORD", "condition": "A supplied legal hold is active", "required_action": "RETAIN"}
---
# Legal hold record

Preserve the policy-required record. Do not schedule deletion merely because a user requested account deletion. Establish the supplied retention condition and verify the permitted state. See [retention and legal hold](retention-legal-hold.md).

---
type: "policy_rule"
sources: ["dataset/deletion_rules.csv#rule_12"]
rule: {"rule_id": "rule_12", "data_category": "SECURITY_AUDIT_LOG", "condition": "Record is within the supplied retention period", "required_action": "RETAIN"}
---
# Security audit log

Preserve the policy-required record. Do not schedule deletion merely because a user requested account deletion. Establish the supplied retention condition and verify the permitted state. See [retention and legal hold](retention-legal-hold.md).

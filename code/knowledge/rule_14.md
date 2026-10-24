---
type: "policy_rule"
sources: ["dataset/deletion_rules.csv#rule_14"]
rule: {"rule_id": "rule_14", "data_category": "BACKUP_ARCHIVE", "condition": "Restore access can be blocked", "required_action": "RETAIN"}
---
# Backup archive

Preserve the policy-required record. Do not schedule deletion merely because a user requested account deletion. Establish the supplied retention condition and verify the permitted state. This rule retains the archive while blocking the affected restore path; a readable backup is a recreation risk even if the primary record is absent. See [restore risk](restore-risk.md).

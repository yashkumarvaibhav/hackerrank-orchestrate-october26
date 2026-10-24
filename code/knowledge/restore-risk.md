---
type: "concept"
sources: ["dataset/deletion_rules.csv#rule_14", "problem_statement.md"]
rule_ids: ["rule_14"]
---
# Restore risk

An accessible restore path can recreate deleted data. Establish the subject link and eligible backup/restore state from evidence. Report an active restore risk, block the affected restore path before dependent record changes, and verify that restore is blocked. Retaining an archive and blocking unsafe restore are compatible; do not delete a policy-required archive. Active sync/import flows likewise must be disabled before they can recreate downstream copies.

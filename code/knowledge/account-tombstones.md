---
type: "concept"
sources: ["dataset/deletion_rules.csv#rule_15", "problem_statement.md"]
rule_ids: ["rule_15"]
---
# Account tombstones

Keep the stable internal user_id needed to reference retained records. Remove name, email, phone, email hash and other prohibited direct identifiers. A stable reference alone does not make the tombstone noncompliant. Do not invent a tombstone or its resource ID from a missing account. Use eligible content evidence to distinguish a compliant tombstone from exposed identifiers.

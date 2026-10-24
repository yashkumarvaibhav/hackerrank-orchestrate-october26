---
type: "concept"
sources: ["problem_statement.md", "code/audit/policy.py", "code/audit/planner.py"]
rule_ids: []
---
# Step ordering

Order FINDING, REMEDIATION, then VERIFICATION. Inside remediation disable flows and block restores before record edits. Required dependency order processes downstream copies before their source; the planner reports conflicts with its canonical operation order. Within each phase use the allowed operation order, then system_id and resource_id. Number steps consecutively from one. Findings and current COMPLETE checks cite eligible evidence; future remediation and verification use an empty evidence_id. Concept notes are never evidence citations.

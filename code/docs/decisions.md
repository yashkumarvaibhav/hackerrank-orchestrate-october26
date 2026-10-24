# Architecture decisions

Recorded 24 October 2026. Measurements use participant data and public sample
labels in evaluation code only. Full-dataset counts describe predictions, not
hidden-label accuracy. The [current comparison](../evaluation/evolution_report.md)
and [archived A/B report](langgraph_ab_report.md) preserve the round results.

## 1. Status follows observed policy violations

Use evidence of remaining prohibited data or active recreation risks to make an
applicable case INCOMPLETE. Keep uncertainty and missing attribution in
diagnostics. Alternatives were trusting workflow COMPLETE claims or treating
every evidence gap as a violation. The early uncertainty-driven snapshot had
442 INCOMPLETE, 66 COMPLETE and 10 NOT_APPLICABLE predictions; the current mix is
351, 157 and 10. Several changes separate these snapshots, so this is not an
isolated status-rule accuracy estimate. Preserve policy-required records and
never manufacture findings to fill an evidence gap. Empty-evidence handling is
specified separately below.

## 2. Relax ownership attribution, keep state cutoffs strict

Default to relaxed attribution: later evidence can link an earlier resource to
a subject, while every state assertion still needs eligible observation and
capture times at or before audit_at. The alternative is strict availability for
ownership too. Current sample status accuracy is 100% in both modes; strict to
relaxed sequence accuracy is 31.25% → 40.62%, and unordered step F1 is 90.76% →
93.15%. Choose the higher-discovery mode while disclosing its departure from a
strict availability interpretation. Future state and citations remain rejected;
relaxed ownership is not permission to use a later deletion as earlier proof.

## 3. Workflow windows supply candidate ownership, never state

Combine compatible request windows, report boundaries, independent anchors and
singleton profile constraints; leave conflicting owners ambiguous. Alternatives
were exact identifier links only, timestamp/rank assignment and resource-suffix
shortcuts. The last two are unsupported. An isolated deterministic sample
ablation on the current code, holding retention obligations fixed, gives relaxed
sequence 34.38% without windows → 37.50% with windows and F1 91.62% → 91.71%;
strict sequence stays 28.12%, with F1 89.14% → 89.27%. The final live full run adds
35 resource associations and retains 412 ambiguous workflow cases. Operation
success or failure does not establish resource state. Reproduce this isolated
comparison with `python3 code/evaluation/workflow_ablation.py`.

## 4. Separate provider roles with bounded fallbacks

Use Ministral 14B for intent with Groq 20B fallback; Groq 20B for comparison with
Cerebras 120B fallback; Cerebras 120B for investigation with Groq 120B fallback.
Media tries Gemini 3.8 Flash, Flash-Lite, then Ministral. Alternatives were one
large model for every task or trusting one classifier. The original combined
live-semantics round improved sample status 90.62% → 93.75% and relaxed F1
91.71% → 93.15%; validation and prompt changes also contributed, so these are
not isolated model-ranking results. Keep content caches, the persistent
200,000-token ceiling and the six-dispatch investigator limit. This retained-change
round made three new successful Cerebras calls using 2,929 tokens.

## 5. Validate original-image and clean-PDF facts in code

Send original PNG pixels to vision and complete pdftotext output for PDFs.
Ground returned identifiers/resources in participant catalogs, bounded OCR
matches or literal text spans; validate dates and final state in code.
Alternatives were using OCR as a vision whitelist, accepting model IDs without
grounding, or rendering/OCRing clean PDFs. The current run accepts 28 of 50
candidates across 15 media units. Controlled checks on the same PNG saw Gemini
3.8 return HTTP 503 in 3.18 seconds and time out on its native route after 30.14
seconds; Flash-Lite succeeded in 3.92 seconds. This supports fallback, not a
claim that JSON mode uniquely caused the failures.

## 6. Keep exact retrieval; no vector RAG yet

Use typed current/historical identifiers, resource links, trace joins and bounded
text search. Alternatives were embedding all evidence, dense top-k retrieval and
a hybrid vector/exact index. The participant corpus has 94 evidence files, 850
identity snapshots, 306 identity-history rows and 4,011 activity events. Exact
links preserve attribution and cutoff checks; the search tool returns at most
20 hits and the investigator dispatches at most six tools. No embedding model,
vector database or Python dependency is needed. There is no controlled vector
RAG accuracy/latency comparison, so the decision rests on corpus size and
provenance needs, not a measured claim that vectors perform worse.

## 7. Drop LangGraph, retain named Python stages

Keep the stage_* split and explicit intent/investigation routing. Alternatives
were the original monolithic method or a StateGraph wrapper. Five fresh runs
per arm produced byte-identical 518-row outputs and identical sample scores.
Median main runtime was 20.634 seconds; LangGraph took 21.791 seconds (+5.61%),
versus 19.935 seconds for the extracted Python runner. LangGraph installed 38
packages including 37 transitive dependencies and added no checkpointing,
parallelism or investigation behavior in this wrapper. Retaining just Python
passed 73 tests and preserved output bytes. Keep exp/langgraph and its report
for review; its worktree folder is removed. Main has no LangGraph dependency.

## 8. Add a small source-linked knowledge bundle (OKF style)

Use one Markdown note per rule plus tombstone, retention/legal-hold, restore-risk
and step-ordering concepts, with YAML type/sources metadata and an index.
Alternatives were repeating prose inside every prompt, vector retrieval or no
knowledge surface. The bundle has 20 files: 15 rule notes, four concepts and the
index; it adds zero dependencies. Read-only read_knowledge exposes allowlisted
topics. All 15 rule snapshots must match every CSV field, including conditions;
tests detect changed actions, changed conditions, missing rules and path/write
attempts. The live knowledge-schema round changed zero predictions or metrics
and passed 77 tests. Its investigator used existing evidence tools, not the
knowledge tool, so live retrieval quality remains unmeasured.

## 9. Complete applicable empty-evidence cases without invented checks

If no policy violation is observed and no verification is available, return
COMPLETE with [] and retain diagnostic gaps. Alternatives were the old minimum-
verification guard, labeling uncertainty as a violation, or inventing checks.
This general rule raises sample status accuracy 30/32 → 32/32 (93.75% → 100%) in
both modes. Step, field, sequence and F1 metrics are unchanged: the official
case_02 and case_04 answers still require one and two verification steps that we
have not recovered. Exactly two current full-dataset rows, case_61 and case_63,
change INCOMPLETE → COMPLETE with [] unchanged; 516 rows are identical. The
anticipated third empty row is absent from this baseline. All 81 tests pass.
COMPLETE with [] is a status convention, not evidence that every copy is gone.

# Architecture decisions

Recorded 24 October 2026. Measurements use participant data and public sample
labels in evaluation code only. Full-dataset counts describe predictions, not
hidden-label accuracy. The final measurements are in
[evaluation_report.md](../evaluation/evaluation_report.md); intermediate round
reports and the archived LangGraph experiment were removed from this package, and
the figures they produced are quoted below where a decision depends on them.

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

Retain relaxed attribution as a participant-side scoring choice, not as a claim
that the strict availability contract permits future knowledge. Compare both
modes on the same 32 official samples: before this review strict/relaxed sequence
was 31.25%/40.62% and F1 was 90.76%/93.15%. For `case_26`, relaxed ownership recovers
the expected absent account check (`account_5684`, `evidence_92`) that strict mode
misses; it still does not recover every expected analytics check. This is concrete
sample support for the default, not proof of hidden-label accuracy. Require an
independent exact subject/resource link and reject conflicting lifetime owners.
Later material may establish ownership only: capture and observation times for
every state assertion and citation remain at or before audit_at. Alternatives
are strict ownership availability and using future state; the former remains an
ablation and the latter is prohibited. See the review report for current scores.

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
Ground image subject/resource pairs in the same OCR view, using a cached
secondary layout when needed; catalogs only disambiguate bounded OCR matches.
Ground PDF facts in literal text spans; validate dates and final state in code.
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
passed 73 tests and preserved output bytes. The experiment branch exp/langgraph
holds the wrapper; its report is not shipped here. Main has no LangGraph dependency.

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

## 10. Correctness review, 25 October 2026

Restore organizer instructions exactly and protect organizer bytes instead of
editing the contract to fit predictions. `AGENTS.md` was later synced to upstream main, whose only change is a corrected
submission-URL typo; the protected hash in the test moved with it. Verify prohibited/linking fields before
summary markers, evaluate known retention/hold conditions at audit_at, and keep
a future verification for every remediated resource even with an unknown copy.
PNG catalog membership cannot establish a subject/resource pair; local image OCR
must corroborate both, allowing bounded OCR errors but rejecting another valid
resource ID. Unresolved intent is re-checked once and then flagged rather than
finalized as COMPLETE. Target-specific HTTP/response failures advance to another
provider; positively identified shared request-shape errors stop. Alternatives
were the earlier shortcuts, which now have individual regression coverage.

Keep expanded gap routing only after comparison with fixes 1–7: strict and
relaxed status, step, field, sequence and F1 scores match in both arms. Bound it
to three exact-alias retrievals, six total dispatches and 12,000 conservatively
charged tokens per logical run, with the global 200,000-token ceiling unchanged.
Budget exhaustion leaves explicit diagnostics and never invents evidence.
Missing retention-condition proof preserves potentially mandatory data and may
verify an observed presence; it is not permission to delete or proof that the
retention condition holds. Current metrics and tokens are in
[the evaluation report](../evaluation/evaluation_report.md).

The resumed review corrected two validator false rejections: keep the typed phone
token during image-pair matching, and use one cached secondary psm6 OCR layout
for a rejected PNG candidate. Each OCR view must independently ground the pair;
resources and subjects cannot be pooled across views. Explicit identifier-field
lists replace the overly broad name suffix regex so operational metadata is not
mistaken for a personal name. Actual image-row guards and synthetic tests protect
both corrections. Instrumentation separately reports core model-loop execution,
read-only alias searches, optional alias interpretation, and fresh HTTP attempts;
316 routed flags must not be presented as 316 model-investigated cases.

## 11. Review every authorized draft with an explicit investigator handoff

Mistral Ministral 14B reviews every authorized plan, with Cerebras 120B fallback.
The alternative was only investigating code-flagged uncertainty, which touched
14/518 cases with a model response in the previous run. Review is a named stage;
its capability is evidence-linked flags only. A separate investigator gets those
flags, retrieves supported candidates, and code validates facts and replans once.
Reviewer output cannot enter the evidence index or serializer. Missing proof alone
cannot justify extra steps. Every inspected citation and tool read is recorded.
Bounded context, two tool dispatches, 600 output tokens, durable per-case/run caps
and content caching limit cost. Unreviewed cases fail visibly; abstention remains
diagnostic. The original sample scores and 518-row baseline are preserved for the
final non-regression report against `838bd2e`.

## 12. Structured prompts and provider output schemas

Keep literal schemas in role prompts and shared Python schemas in sync through
tests. Include explicit untrusted-data rules, abstention and a valid fictional
example in each prompt; no organizer labels enter prompts. Move alias-search
interpretation out of inline source text. Pass the schema as response_format on
supported turns, separating Groq/Cerebras tool execution from final formatting.
Best-effort provider decoding accommodates optional fact fields; strict local
shape and evidence validation remain authoritative. Schema changes invalidate
cache identity and their bytes participate in conservative budget reservations.
Preserve an accepted intent correction across a newly authorized review handoff,
and count both investigator passes when this bounded path occurs.

## 13. Complete read-only tool contracts and guarded final comparison

Document when each tool applies, exact argument meanings, result fields, bounds,
errors and strict/relaxed cutoff behavior. Raw resource reads can contain older or
conflicting copies; bounded search cannot prove absence. Policy notes do not prove
case state or a retention condition. Complete descriptions travel with the tools.
Preserve 8,000-TPM Groq pacing using an admission estimate separate from the full
byte upper bound reserved by hard token budgets; provider 429s remain bounded and
windows settle to measured usage. The reviewer has a 4,000,000-token role cap in
this larger experiment, initially inside a 6,000,000-token run ceiling (later raised to 10,000,000 by the user); the smaller
unflagged global default is unchanged. The per-case cap and two-dispatch limit are
unchanged. Proposed future steps use target_state and FUTURE_AFTER_REMEDIATION in
the compact brief so the reviewer does not confuse planned treatment with current
observations. The serialized code-owned plan is untouched by this presentation.

The design-round guard required every public metric to be nondecreasing in both
modes, review participation for every authorized case, and a row-by-row diff of
the 518 predictions against `838bd2e` with separate final-invocation, cache-response
and development token totals. The result is summarized in evaluation_report.md; no
full-dataset hidden-label accuracy is inferred from the diff.

The finalized reviewer uses one focused optional lookup by default (the configured
ceiling remains two), and its evidence-linked handoff carries the same compact
brief to the investigator. Review-only investigation uses up to three dispatches;
combined retrieval remains bounded to six. This avoids repeating identity and
resource enumeration while preserving independent tool/source checks. Reviewer
flags cannot change authorization through a review-only investigator response.

Integration exposed an extraction regression after prompt/schema rewriting.
Typed resource-ID constraints, explicit subject-ID rules, and recovering exact
identifiers already quoted in a local span preserve the prior observations. Every
recovered identifier still passes independent source/OCR subject-resource pairing.
A physically present customer-uploaded attachment with the required document
structure is normalized to an attachment observation. Invalid facts/items are
rejected individually so independently valid candidates survive. No source/time
check is relaxed. HTTP 429 now advances to the configured fallback with persisted
Retry-After; only allowlisted numeric quota headers are retained. Actual Cerebras
request quotas, rather than the earlier token-only estimate, explained the waits.

Case-stage outage recovery preserves the code plan. An exhausted review or investigator provider chain retries the same completion twice with 1s/2s backoff, retaining tool history and the original hard token/dispatch caps. If still unavailable, the stage records status=unavailable and decision_preserved=true, discards partial facts/flags, and the run continues. The final summary and degraded_cases.json name affected case IDs/stages. Cache-only misses remain visible errors; budget exhaustion stops inference and is recorded as an unavailable stage. The investigator chain is Cerebras, Groq, then Mistral ministral-14b-latest. The reported 05:20 IST transport interruption was a local network outage; it is not evidence of a Groq defect.

Positive intake followed by a negative or null investigator authorization receives the same focused scope check. Accepted quoted intent clears stale disagreement on replan. All investigation passes, including alias retrieval and the reviewer handoff, share six total dispatches per case; models still cannot write output status or steps.

During the resumed full run, an exact accounted replay established that Mistral rejects required tool choice plus JSON schema with error 3051. Required-tool turns now omit response_format; final JSON and supported auto-tool turns still pass the schema, and code-side validation is unchanged. The identical request then succeeded. A full local investigator TPM window advances to its next configured fallback; single-target throttling and the Groq 8,000 TPM ceiling remain enforced.

The user explicitly raised only the whole-run ceiling to 10,000,000 tokens to finish reviewer-contract-v1. Reviewer role 4,000,000, per-case/mode 45,000, reviewer output 600, investigator output 1,500, one reviewer lookup and six combined investigator dispatches remain unchanged. A cap exhausted during retry stops new inference immediately, records reason_type=budget_exhausted, discards partial stage facts and preserves the code plan; it cannot turn an outage into a whole-run crash. The cumulative budget and original run ID are retained across resumes.

The first completed pass had 104 degraded cases (100 review stages and seven investigator stages, with overlap), caused by temporary rate-limit cooldowns. For batch processing, exhaustion of eligible targets due only to cooldown/local TPM windows now raises a distinct CooldownPending signal. The controller waits for the earliest eligible target, bounded to 600 seconds per completion and 30-second sleep chunks; waiting consumes no HTTP retry or token reservation. Real provider failures retain their bounded retry/fallback policy. The targeted --rerun-degraded command requires a complete matching run ID/attribution/output/diagnostics checkpoint, replaces only affected cases, and saves all 518 rows after each bounded recovery pass. Usage separates measured tokens, gross reservations, unsettled reservations and final charged tokens by provider.

The user subsequently authorized only the overall ceiling to rise to 15,000,000. The already-running recovery finished all 104 affected cases in one pass with zero degraded cases while still under its 10M invocation ceiling (8,349,115 charged tokens); it did not need another inference run. Final cache-only sample verification and reports use the authorized 15M ceiling. All 414 unaffected rows and diagnostics are preserved; the final 518-row output is byte-identical to 838bd2e. No per-case, reviewer, output, alias or tool cap changed.

## 14. Isolate semantic requests and ship actual response replay

The recovered v1 decisions passed scoring but a clean default replay at 1935026 reproduced the investigator cache-miss crash (exit 1). Shared investigator facts changed later case inputs; provider-specific cache selection and schema flags could also change a subsequent request. Each top-level case now forks mutable index containers, retains its validated facts during its bounded replans, then restores the immutable base. Canonical tool IDs/arguments and JSON inputs remove representation differences. The first successful response is pinned by semantic request identity before transport selection; subsequent provider/cache/cooldown changes cannot replace it. Generation failures needed for a format-only final turn are recorded as exact request outcomes rather than TTL-dependent replay instructions. Groq context clipping uses static configured limits, independently from observed pacing quotas.

Default no-key cache misses record a loud unavailable stage and preserve the code decision. A plain-JSON bundle (nested archives are not accepted in the submission) contains only actual model responses/control outcomes used by the fresh full pass plus the public-sample scoring; code still rereads participant evidence, dispatches tools and validates every fact. No completed CSV, status, plan or case-answer lookup is bundled. The new logical run is reproducible-full-v2 with a 15M cap. Organizer-confirmed input-file row order supersedes numeric sorting; AGENTS.md and participant data remain unchanged.

Final comparison rejected one candidate-row change: a mixed resource/intent investigation confused required audit retention with withdrawal of an explicit deletion request. Positive-intake mixed investigations now reserve one of the same six dispatches for a focused consent-only review with resource/policy handoff context removed. Valid initial facts survive this review. Code rejects a negative consent override when its own affirmative quote contradicts that answer. Synthetic tests cover both the six-dispatch bound and this policy/consent separation; no case-specific prediction rule is added. The complete final pass is replayed under the same logical run and cumulative 15M cap; candidate/preliminary costs remain in round totals. Export selects only the final complete pass rather than earlier failed optional attempts.

## 15. Abstain on resources whose owner is not in the data

In the default relaxed mode the 32 public samples expect 193 steps; 170 match and 23 are missed
(plus 2 extra). All 23 are verification steps: 14 `VERIFY_RECORD_ABSENT`, 7 `VERIFY_RECORD_ANONYMIZED`
and 2 `VERIFY_RECORD_PRESENT`. For 20 of them the resource appears in the participant data only in
`deletion_worker` activity rows, whose details name no person. Eleven of those are also listed in bulk
exports such as `evidence_92`, which show the resource's state (404, anonymized) but not whose it is; the
other nine appear nowhere else. The remaining three (`account_004`, `audit_record_6645`,
`audit_record_5569`) occur in no participant file at all, so nothing can recover them.

Ownership of those 20 can only come from the request windows, and the windows tie. Of the 550 requests
(32 samples and 518 evaluation cases), 464 share their `reported_at` with at least one other request
(37 pairs, 122 triples and 5 larger groups; only 86 are alone). Using the attribution rule in code,
19 of the 20 worker events fall in a window with two or more candidate cases, and for three the worker row
is later than the true owner's `reported_at`, so no window rule reaches it.

Two tempting tie-breakers do not hold up:

- **Request order.** The 2026-08-30 batch was requested in the order case_29, case_28, case_27 (and 539),
  but its worker deletions ran for 28 (10:46), 27 (10:57), 29 (11:06). Across the sample pairs that share a
  batch and have a known worker event, 6 pairs agree on order and 7 disagree.
- **Reported status against worker result** (COMPLETE with SUCCESS, NOT_STARTED with FAILED,
  PARTIALLY_COMPLETE with PARTIAL). Among the 85 known sample pairs the mapping holds for 52 (61%). On the
  20 missed events it leaves exactly one candidate for 4 (all correct), leaves 16 tied or empty, and removes
  the true owner from 3 of the 17 events a window can reach (a successful anonymization for a NOT_STARTED
  request, for example).

Decision: leave these resources out rather than guess. Wrong steps are penalized as extras, and a guess
would be right for only a minority of the tied events. A small judge model, more model voting or a
different orchestration (see 7) cannot help, because the missing fact is not in the data: no field links
these worker rows to a person. This is a known cap on sample sequence accuracy, not an unfinished fix. The
figures come from the relaxed-mode sample predictions and the participant CSVs; they describe the public
samples, and the same ambiguity is expected in the 518 evaluation cases.

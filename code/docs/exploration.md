# Dataset exploration: Ghost Data Still Exists

Explored on 24 October 2026. This is a data investigation and architecture discussion, not a solver. No prediction file, solution implementation, model installation, or dataset changes were made. The challenge deadline is not configured in the repository.

## 1. Scope and method

Read the root `AGENTS.md` and `problem_statement.md` completely before exploring the participant data. Sources for this report are those two contracts and files under `dataset/`. No organizer truth, generator implementation, hidden labels, or private review files were inspected. `sample_output.csv` was used only as the public specification for the three worked examples and for structural checks of public samples.

CSV profiling used Python's CSV reader, including uniqueness, blanks, date ranges, and joins. All 28 JSON files parsed successfully. All 24 SQL exports loaded successfully into separate, disposable in-memory SQLite databases; no persistent source database was opened or changed. Logs were inspected as text, including trace relationships. Text was extracted from all four PDFs; the two-page delivery attachment and the one-page security extract were also rendered and visually inspected. Two PNGs were opened visually and OCR was run across the 11 PNGs to check retrieval and search for missing subject links. OCR output and rendered pages live only in a temporary directory outside the repository.

The evidence directory contains **94 files, totalling 2,934,541 bytes**: 24 SQL, 28 JSON, 26 LOG, 4 PDF, 11 PNG, and **one TXT**. Consequently, two TXT examples do not exist; the one supplied TXT was read in full. The nine CSVs are additional files.

The main architectural implication is that most work is exact retrieval and time-aware state reconstruction. Natural-language interpretation is a smaller component. The main data limitation is that some expected sample resources have clear state evidence but incomplete subject attribution before the cutoff. Those gaps are made explicit below rather than filled using sample labels or later files.

## 2. Profile of every CSV

All nine CSVs have consistent row widths. None of the populated CSVs has an empty cell or an exact duplicate row. Evidence JSON does contain meaningful nulls; the absence of CSV blanks does not mean every evidence field is populated.

### `dataset/deletion_requests.csv`

**518 rows; 163,664 bytes.** Columns: `case_id,email,requested_at,reported_status,reported_at,audit_at,request_text`.

- Distinct values in column order: **518, 517, 508, 3, 238, 72, 375**.
- Workflow claims: `COMPLETE` 254; `PARTIALLY_COMPLETE` 152; `NOT_STARTED` 112. These are not predicted labels.
- `requested_at`: 2026-01-05T06:00:00Z through 2026-09-24T08:00:00Z.
- `reported_at`: 2026-01-06T06:00:00Z through 2026-09-26T02:00:00Z.
- `audit_at`: 2026-01-29T12:00:00Z through 2026-10-01T12:00:00Z.
- All rows satisfy `requested_at <= reported_at <= audit_at`.
- IDs run from `case_33` to `case_550`, in numeric suffix order. This differs from ordinary lexicographic string order; the eventual serializer should resolve the intended sorting convention explicitly rather than inherit input order accidentally.
- Matching request emails case-insensitively: **418 match current emails; 100 require historical email lookup; zero are unresolved** against the supplied identity and history CSVs. No resolved evaluation subject's current snapshot is dated after that case's audit cutoff.
- The repeated email is `ingrid.dahl@outlook.com`, in `case_33` and `case_52`, with different audit times and request times. A cache keyed only by email would merge distinct investigations.
- Request text includes explicit deletion, multilingual requests, and explicit non-deletion instructions. For example, `case_538` asks for marketing removal only and continued receipts/service messages. This is an intent distinction, not a reason to execute account deletion. No evaluation predictions were generated during exploration.

### `dataset/sample_deletion_requests.csv`

**32 rows; 9,010 bytes.** Same seven columns as evaluation requests. Distinct values in column order: **32, 32, 30, 3, 22, 13, 32**.

- IDs `case_01` through `case_32` are disjoint from evaluation IDs.
- Workflow claims: `COMPLETE` 17; `PARTIALLY_COMPLETE` 5; `NOT_STARTED` 10.
- `requested_at`: 2026-08-17T12:00:00Z through 2026-09-13T11:00:00Z.
- `reported_at`: 2026-08-19T12:00:00Z through 2026-09-15T11:00:00Z.
- `audit_at`: 2026-09-03T11:30:00Z through 2026-10-01T12:00:00Z.
- All rows have chronologically ordered request, report, and audit times.
- **29 current-email matches and 3 historical-email matches**: `case_10`, `case_29`, `case_30`.
- The text includes Spanish (`case_02`) and French (`case_03`). Portuguese is also visible in evaluation text, for example `case_546`. This is an observed set of examples, not a complete language census.
- Across sample and evaluation requests together there are **398 distinct exact request texts**, so caching semantic classifications can save repeated work.

### `dataset/sample_output.csv`

**32 rows; 38,648 bytes.** Columns: `case_id,deletion_status,steps_json`. Case IDs are unique and match all 32 sample requests.

- Public expected statuses: **10 COMPLETE, 22 INCOMPLETE, zero NOT_APPLICABLE**. The sample set therefore does not test the non-deletion branch.
- **193 steps** overall: 41 FINDING, 41 REMEDIATION, 111 VERIFICATION.
- Every `steps_json` parses as JSON. Every step has exactly the seven required fields and consecutively numbered steps.
- Every sample follows the documented phase order, operation rank, and ascending system/resource tie-breakers.
- Of 17 workflows claiming COMPLETE, **11 public answers are INCOMPLETE**. Of 10 claiming NOT_STARTED, **3 public answers are COMPLETE**. A workflow-status baseline would fail in both directions.
- These are public descriptive statistics, not an evaluation score for a system we have built.

### `dataset/user_identities.csv`

**850 rows; 126,411 bytes.** Columns: `user_id,name,email,phone,email_hash,updated_at`. Distinct values: **850, 847, 850, 850, 850, 850**.

- Stable user IDs, emails, phones, and hashes are unique in this snapshot; names are not unique.
- `updated_at`: 2023-06-22T10:59:00Z through 2026-08-30T01:02:00Z.
- All **850 supplied current hashes equal SHA-256 of the exact current email string**. This was checked, not assumed. Supplied historical hashes should still be preserved as explicit aliases; transformations used to compute future hashes should not be invented.
- The snapshot is an identity directory, not proof that an account profile still exists in a service. A directory entry remains useful after the service record is removed.

### `dataset/user_audit_log.csv`

**306 rows; 36,709 bytes.** Columns: `audit_id,user_id,event_time,field_name,old_value,new_value`. Distinct values: **306, 196, 198, 3, 306, 306**.

- 107 email changes, 107 email-hash changes, 92 phone changes, affecting 196 users.
- `event_time`: 2024-12-14T16:31:44Z through 2026-06-03T08:42:31Z.
- Every referenced `user_id` exists in the identity CSV.
- Both ends of each change matter. `user_10` has two successive email changes, so collecting only the immediately previous address loses an older valid alias.
- `audit_id` can support an identity-history assertion. It does not establish a downstream record's present state by itself.

### `dataset/system_activity.csv`

**4,011 rows; 657,360 bytes.** Columns: `activity_id,event_time,event_type,source_system,target_system,resource_id,reported_result,details`. Distinct values: **4,011, 4,011, 17, 11, 19, 3,948, 3, 4,011**.

- `event_time`: 2026-01-04T14:56:29Z through 2026-10-01T10:18:34Z.
- Results: SUCCESS 2,914; FAILED 721; PARTIAL 376. There are fewer resource IDs than rows, so an event is not a resource and latest row number is not latest state.
- Event counts: DELETE_RECORD 890; UPDATE_RECORD 672; SYNC_RECORD 447; INDEX_RECORD 400; SEND_EMAIL 368; REFRESH_CACHE 284; RETAIN_RECORD 206; ANONYMIZE_RECORD 204; REDACT_RECORD 173; CREATE_EXPORT 155; CHECK_DATA_FLOW 89; DISABLE_DATA_FLOW 36; BLOCK_RESTORE 36; CHECK_RESTORE_ACCESS 28; LINK_RESOURCE_IDENTITY 12; CLASSIFY_REQUEST 10; RESTORE_BACKUP 1.
- No `case_id`, subject-email column, or evidence-file foreign key exists. Some `details` contain useful links; many only mention the resource. The 12 catalog-link rows help locate resources but need corroboration and time filtering.
- IDs are not timestamps: `activity_4000` onward include earlier catalog events appended after other rows. Sort and filter by `event_time`.
- A successful delete is a claim about an attempted operation. A later readback, replica row, enabled connector, or allowed restore can contradict it. Failed attempts also do not prove that the resource remains forever.

### `dataset/deletion_rules.csv`

**15 rows; 1,039 bytes.** Columns: `rule_id,data_category,condition,required_action`. Distinct values: **15, 15, 9, 4**. There are seven DELETE, three REDACT, two ANONYMIZE, and three RETAIN rules.

- DELETE: USER_PROFILE (`rule_01`), SECONDARY_IDENTIFIER (`rule_02`), SEARCH_INDEX_ENTRY (`rule_03`), CACHE_ENTRY (`rule_04`), subject-only SUPPORT_ATTACHMENT (`rule_06`), USER_EXPORT (`rule_09`), MARKETING_PROFILE (`rule_10`).
- REDACT: shared-context SUPPORT_MESSAGE (`rule_05`), email-bearing EMAIL_DELIVERY_LOG (`rule_11`), ACCOUNT_TOMBSTONE retaining only the permitted stable reference (`rule_15`).
- ANONYMIZE: attributable ANALYTICS_PROFILE (`rule_07`) and PRODUCT_TELEMETRY (`rule_08`).
- RETAIN: SECURITY_AUDIT_LOG within its supplied retention period (`rule_12`), active LEGAL_HOLD_RECORD (`rule_13`), BACKUP_ARCHIVE whose restore access can be blocked (`rule_14`).
- DATA_FLOW is not a row in this CSV. Disabling recreation paths comes from the project contract and supported process evidence. Blocking restore is compatible with retaining the backup archive.
- Conditions matter. Attachment ownership, active legal hold, and retention dates need evidence; category-to-action lookup alone is insufficient.

### `dataset/evidence_files.csv`

**94 rows; 11,089 bytes.** Columns: `file_id,file_path,origin,captured_at`. Distinct values: **94, 94, 30, 93**.

- `captured_at`: 2026-01-29T11:44:59Z through 2026-10-01T12:00:00Z.
- Every manifest path resolves relative to `dataset/`. All 94 listed files exist; no evidence file is unlisted.
- The manifest provides a source ID and availability/capture time, not a case association. `origin` and the directory are useful parser hints, not subject labels.
- `file_id` is the evidence citation used in output steps; an internal SQL table name, filename, trace ID, or JSON path is not a substitute citation.

### `dataset/output.csv`

**Zero data rows; 35 bytes.** Header exactly `case_id,deletion_status,steps_json`. It is a header-only template, not 518 empty case rows. The eventual submission belongs at repository-root `output.csv`; this exploration did not create it.

## 3. What the evidence files actually contain

### SQL: primary and replica state, not just successful deletion events

Opened `evidence_54`, `evidence/databases/customer_accounts_failover_replica_20260902.sql`, fully. Capture: **2026-09-02T23:00:00Z**. It defines primary and failover customer-profile tables. The primary has three rows; the failover has four. `account_005` / `user_05` / `leila.haddad@yahoo.com` remains in the failover and is absent from the primary. Similar names such as Karim El-Masri and Mateo Rios Gil are unrelated rows. Checking only the primary would miss the remaining copy.

Also opened `evidence_05`, `evidence/databases/customer_data_read_replica_20260921.sql`. Capture: **2026-09-21T10:00:00Z**. Tables wrap business records in `record_json` alongside `resource_id`, `origin_system`, `collection_name`, and `updated_at`. Primary: 30 rows; read replica: 31. The replica-only row is **`account_994` / `user_53` / `diya.k4436@outlook.com`**. Parse nested JSON and preserve physical table/topology, not merely a merged resource-ID set.

Additional structural inspection of `evidence_93`, `customer_data_inventory_20260916.sql`, found typed service tables plus `snapshot_scope(origin_system,captured_at)`. This scope metadata helps distinguish a captured empty service from a service that was never exported. All 24 SQL files were loadable. Separate imports avoid table collisions between independent snapshots.

`evidence_57`, `customer_search_primary_20260910.sql`, also demonstrates a useful dependency: `search_001` contains `source_resource_id=account_006`. That is a grounded downstream-to-source link; matching similar-looking numeric suffixes is not.

### JSON: multiple layouts and actual fields behind state words

Opened and inspected `evidence_51`, `evidence/records/customer_data_snapshot_bundle_20260915.json`, fully. Its `exported_at` and snapshot capture times are **2026-09-15T12:00:00Z**. It contains an empty account-profile collection, two deleted-customer references, and two security-audit records. `tombstone_440` keeps only `subject_reference=user_541` with null name/email/phone/hash. `tombstone_9178` keeps `subject_reference=user_542` **and all four direct identifiers**. Both say `account_status=DELETED`; that status alone does not distinguish compliance.

Opened `evidence_92`, `evidence/records/service_resource_export_20260915_114455.json`, including the six records used in case_26 below. It uses `service_exports`, then service-specific arrays such as `profile_lookups`, `profiles`, `restore_entries`, `connectors`, `audit_records`, and `tickets`. `observed_at` is per record; the export time is separate. A 404 with null profile, a false enabled flag, a false restore permission, and null identifier fields are distinct observable facts.

Opened `evidence_59`, `customer_export_jobs_20260914.json`, fully: `export_001` has an owner email, a future expiry, and `download_available=true`; a decoy export has another owner and `download_available=false`. This needs attribution plus policy, not a file-extension heuristic.

Also inspected `evidence_56`, `customer_analytics_report_20260907.json`, fully. `analytics_901` has null user/email/phone/hash but retains shopping metrics; `analytics_824` contains another person's identifiers. Keeping metrics can comply with anonymization, whereas keeping a linkable email hash cannot. Resource attribution must be established separately once direct identifiers disappear.

All 28 JSON files parse, but they do not share one schema. Top-level forms include `snapshots`, `service_exports`, and `records`; source keys include both `source` and `origin`.

### LOG: join traces before interpreting results

Inspected `evidence_01`, `service_events_ap_south_20260915.log` (104 lines), and `evidence_06`, `structured_service_events_eu_west_20260918.log` (112 lines), including their start/end records. The former is logfmt-like text; the latter has a timestamp prefix followed by JSON. Both mix operational noise with customer lookups, retries, and read results. Their export-completion timestamps match their manifest captures. An identifier may occur only on a lookup-start line and the resource only on its completion line.

Inspected `evidence_61`, `support_replica.log`, fully (10 lines). At **2026-09-17T22:00:04Z**, `trace_id=tr-rp-002` queries `nadia.ionescu@yahoo.com`; at **22:00:05Z** the same trace reports `resource_id=support_002 rows=1`; at **22:00:06Z** it reports `marker_found=false`. The neighboring `nadia.popescu@yahoo.com` / `support_5914` entry is a different identifier, not part of this history. This is a concrete two-hop case-to-evidence connection.

`evidence_94`, `resource_lookup_trace_20260926_103856.log`, has 58 lines, 28 readback traces, and `dropped=0`. Its readbacks include HTTP status, actual field values, connector enablement, restore permission, and retention dates. Distinguish these observations from `reported_result` in the activity CSV.

A hash-only example is in `evidence_01`, line 92: `analytics_9914` has a successful contact read and `correlation_key=44a65154bfd8e408852578fbd76813d094d1944f255ac1769ee81ba90492f10e`. This is **the old hash in `audit_283` for `user_12`**, not their current hash. Exact current-email search would miss it. This demonstrates attribution; the policy category must still come from the business context rather than the service name alone.

### PDF: ordinary documents with identifying facts and retention context

Read all pages of `evidence_58`, `evidence/documents/delivery_correction_attachment.pdf`, using text extraction and visual rendering. It is a two-page delivery-address correction request containing **`support_001`, CS-4827, Priya Raman's email and phone, and order ORD-20264827**. The business request was received in June; page two records capture on **12 September 2026 at 07:30 UTC**, matching the manifest. A document's old transaction date does not make its later capture available before that capture. The extraction splits `10:24 UTC` and `07:30 UTC` across table cells; layout awareness matters for dates.

Read and visually inspected `evidence_55`, `security_retention_extract.pdf`. Its one-page signed journal extract gives **`audit_record_003`, `subject_reference=user_03`, account closure recorded 25 August 2026 at 04:03 UTC, and retention through 25 August 2027 at 04:03 UTC**, with a valid integrity seal. Its issue/capture time is 5 September 2026 at 06:30 UTC. This supports retaining a record when the applicable cutoff lies within its retention period, not deleting it merely because it names the subject.

Also extracted both pages of `evidence_18`, `account_history_report_20260718.pdf`, and `evidence_27`, `legal_retention_register_20260529.pdf`. They contain a customer/order statement and a disputed-orders/tax register with retain-until dates respectively. Neither is an explicit deletion verdict. Legal or retention context must be linked to the correct record; the register is not blanket permission to retain all customer data.

### PNG: OCR is useful, but exact identifiers and conflicting links need checking

Visually opened `evidence_04`, `evidence/images/account_admin_console_20260926.png`. It shows **Haruka Sato, `user_11`, `account_5762`, `haruka.s1838@zoho.com`, a phone, and support reference `support_9538`**. Capture: **2026-09-26T11:00:00Z**. These are business UI fields; no explicit audit verdict appears. OCR retrieved the principal IDs and email but corrupted smaller text, including a support ID in an activity line. The visual field and OCR transcription must remain distinguishable.

Visually opened `evidence_60`, `evidence/images/marketing_profile_console.png`. It displays **Soo-jin Park, `marketing_001`, `sj.park@naver.com`, a phone, and a live audience profile**. Last refresh is **2026-09-15T23:40 UTC**; capture is **2026-09-16T07:20:00Z**. This demonstrates that a screenshot can contain personal data without any deletion language.

There is a **cross-source attribution conflict**: `activity_4008` at 2026-09-16T07:27:01Z links `marketing_001` to `kwame-mensah@proton.me` / `user_09`, whereas the screenshot contains the different person above. A matching resource ID is useful retrieval evidence but does not make contradictory subject fields disappear. Preserve both observations and their times; do not silently overwrite one with the other. Similarly, an activity after a case's cutoff cannot repair attribution at an earlier cutoff.

OCR ran successfully on all 11 PNGs. That is extraction coverage, not a claim that every OCR character is correct or that every image was visually reviewed.

### TXT: one full handover, many subjects

Read the sole TXT, `evidence_03`, `evidence/records/customer_account_handover_20261001.txt`, fully (4,488 bytes). Its snapshot and manifest capture both equal **2026-10-01T12:00:00Z**. Pipe-delimited lines give timestamp, system, resource, category, observed state, and subject value. It mixes current emails, uppercase emails, stable user references, and `no direct identifier` descriptions across multiple people. It directly supports the case_11 investigation below. It must be filtered by contents, not assigned wholesale to the first matching case.

## 4. How a request connects to evidence

The grounded chain is:

`case + cutoff -> request intent -> supplied email -> stable user -> all eligible aliases -> matching content -> traces/resource links -> resource observations -> policy -> ordered steps`.

1. **Authorize first.** Interpret `request_text`, including negation and scope. “Remove me from marketing lists only” and “do not close the account” do not authorize account deletion. The public samples contain no NOT_APPLICABLE answer, so later evaluation needs participant-created negative cases.
2. **Resolve email to subject.** Match current email or historical `old_value`/`new_value` in email history; join by stable `user_id`. Do not infer `user_11` from `case_11`: that sample actually resolves to **`user_32`**.
3. **Build typed aliases with time and provenance.** Keep current and prior emails, hashes, phones, and stable user references. Lowercase email matching is needed for uppercase evidence. Normalize phone formatting cautiously and keep original strings. Names can help retrieval but are not unique. Do not strip Gmail dots, remove plus tags, or infer name similarity as identity without evidence.
4. **Recover multi-hop history.** For `case_10`, `audit_121` links `nadia.ionescu@yahoo.com` to `nadia.petrescu@yahoo.com`, then `audit_238` links that intermediate address to `n.petrescu@yahoo.com`. Corresponding hash transitions are `audit_122` and `audit_239`. The old Yahoo address connects through `tr-rp-002` to `support_002` in evidence_61. This is evidence-backed alias expansion, not approximate name matching.
5. **Retrieve exact content and expand bounded links.** Search typed identifiers inside JSON, every relevant SQL table, PDF text/OCR, and logs. Expand a matched trace using `(file, service/instance where needed, trace_id)`. Follow explicit `source_resource_id`, catalog mappings, document references, and `subject_reference`. A filename or shared capture date is not subject membership.
6. **Carry two clocks.** Reject files with manifest capture after `audit_at` under this repository's strict availability rule; also reject internal observations/events after `audit_at`. A later capture containing an earlier-looking business date still cannot be used as earlier available evidence. Filter identity events by their own times too. Equality with the cutoff is allowed.
7. **Reconstruct per physical copy.** A primary and replica may disagree. A deleted account does not imply a deleted search document. Preserve observation time, capture time, source location, and proof of query/snapshot coverage. Mere absence from a partial export is not proof of global absence.
8. **Separate facts from policy.** Derive present/absent, null/non-null fields, attributable/unlinked state, enabled/disabled, and restore permission from evidence. Apply category and condition afterward. A null profile and 404 support absence; the word SUCCESS in an operation row does not. A retained stable reference in a support/security record is different from an attributable analytics profile, which must be anonymized.
9. **Emit the exact schema deterministically.** There are only three phases and the enumerated operations/states. Findings and COMPLETE verifications cite visible file/activity/audit IDs. All remediation and all verification steps in an INCOMPLETE answer use `evidence_id=""`, including checks of already compliant resources.

The output sorting rule is explicit in `problem_statement.md`: phase, operation rank in its table, then ascending `system_id`, then `resource_id`. In particular, findings list active flows before restore risks, but remediation disables flows and blocks restores before record changes. The repository also demands downstream-before-source ordering when dependencies require it. The inspected samples satisfy the operation sort; arbitrary dependency conflicts with the tie-breaker are an unresolved specification edge case, not a reason to invent a new operation or silently change ordering.

## 5. Three public sample walkthroughs

Notation below records the exact expected `step_no`, phase, `system_id`, `resource_id`, operation, state, and citation. “Supported” means supported by the participant inputs at the cutoff, not merely present in the expected output. Where attribution or a policy condition is missing, it is identified explicitly.

### A. `case_26`: expected COMPLETE, six verification steps

**Request:** `almeida.mariana@gmail.com`, requested 2026-08-30T12:00:00Z. The request asks to check the latest state, confirm the profile is gone, and ensure remaining records cannot identify the person. It is a deletion audit request. Workflow claim: NOT_STARTED at 2026-09-02T12:00:00Z. **Cutoff: 2026-09-15T12:00:00Z.**

The identity CSV resolves this email to **Mariana Almeida / `user_26`**, updated in 2025, with no supplied identity-change history. `evidence_92` was exported at **2026-09-15T11:44:55Z**, before the cutoff. All six following observations also precede the cutoff.

1. **VERIFICATION | account_service | account_5684 | VERIFY_RECORD_ABSENT | ABSENT | evidence_92.** `service_exports.account_service.profile_lookups` contains a read at **09:01:48Z**, `status_code=404`, `profile=null`. This proves the resource's absence. `rule_01` requires deletion of user profiles. **Attribution gap:** this readback has no email, stable user reference, or lookup key, so it does not independently link `account_5684` to Mariana.
2. **VERIFICATION | security_service | audit_record_5416 | VERIFY_RECORD_PRESENT | PRESENT | evidence_92.** `security_service.audit_records` contains this resource at **10:56:58Z**, `subject_reference=user_26`, event PRIVACY_REQUEST_ACCEPTED, `retention_until=2032-06-30T23:59:59Z`. This supplies both subject attribution and the retention condition for `rule_12`; preserve and verify presence.
3. **VERIFICATION | support_platform | support_4715 | VERIFY_RECORD_REDACTED | REDACTED | evidence_92.** At **10:00:05Z**, the ticket retains `customer_reference=user_26` and an order-follow-up excerpt, while requester name/email/phone are null. This supports retained conversation context with direct fields redacted under `rule_05`. There is no reason to delete the whole shared conversation.
4. **VERIFICATION | analytics_platform | analytics_4566 | VERIFY_RECORD_ANONYMIZED | ANONYMIZED | evidence_92.** At **11:29:16Z**, `customer_reference`, email, phone, and email_hash are all null; only an audience cohort remains. This supports the anonymized state required by `rule_07`. **Attribution gap:** the readback itself has no subject link. `activity_3603` records a prior anonymization attempt on this resource, but its details do not name Mariana or user_26.
5. **VERIFICATION | integration_service | data_flow_6244 | VERIFY_DATA_FLOW_DISABLED | DISABLED | evidence_92.** At **10:15:29Z**, `customer_reference=user_26`, `enabled=false`, `last_delivery_status=stopped`. This proves the subject-linked connector is disabled, satisfying the no-recreation requirement.
6. **VERIFICATION | backup_service | backup_3120 | VERIFY_RESTORE_BLOCKED | BLOCKED | evidence_92.** At **10:58:35Z**, an archive key and `customer_reference=user_26` remain, but `restore_allowed=false`. `rule_14` permits retention with restore access blocked, so this is a blocked-restore check, not deletion of the archive.

All expected steps cite evidence_92 because they describe observed current states, and the operation ordering explains why the security check precedes redaction and anonymization even though the observation timestamps differ. `activity_3600` reports FAILED for a deletion attempt on account_5684 on 2 September; the later 404 establishes a different observed state and illustrates why attempt results are insufficient.

**What cannot honestly be derived:** `evidence_02`, `customer_data_snapshot_bundle_20260917.json`, is captured on **17 September**, after this cutoff. It explicitly connects account_5684 to Mariana and also shows that account present. Neither its subject link nor its later state is eligible for the case_26 decision. The account resource attribution and the association of anonymized analytics_4566 with this particular subject were not found in eligible text/SQL/JSON inputs, PDF text, or the PNG OCR search. Four steps have direct eligible subject links; steps 1 and 4 have eligible state proofs but incomplete attribution. The public label is COMPLETE, but a strictly evidence-grounded solver cannot claim to have fully proved that exact subject-specific answer from these observations alone. The sample answer must not become a hardcoded mapping.

### B. `case_11`: expected INCOMPLETE, fourteen steps

**Request:** `novak.tomasz@icloud.com`, requested 2026-09-09T12:00:00Z, explicitly asks for account erasure and covered copies. Workflow claim: COMPLETE at 2026-09-12T12:00:00Z. **Cutoff: 2026-10-01T12:00:00Z.**

The identity CSV resolves this to **Tomasz Novak / `user_32`**, not user_11. There is no supplied history for this subject. `evidence_03` is captured exactly at the cutoff, so its observations are eligible. Its relevant lines are:

- account_service / account_4248 / USER_PROFILE / NOT_FOUND / the request email.
- search_service / search_052 / SEARCH_INDEX_ENTRY / FOUND / the request email.
- analytics_platform / analytics_2034 / ANALYTICS_PROFILE / IDENTIFIABLE / the request email.
- support_platform / support_864 / SUPPORT_MESSAGE / IDENTIFIABLE / the request email.
- integration_service / data_flow_9522 / DATA_FLOW / ACTIVE / the request email.
- security_service / audit_record_9394 / SECURITY_AUDIT_LOG / FOUND / user_32.

These lines connect through actual email or stable subject reference, not file proximity. `activity_3801` reports a successful delete attempt on account_4248 on 12 September; the later NOT_FOUND corroborates account absence but does not clear downstream resources.

1. **FINDING | search_service | search_052 | REPORT_REMAINING_RECORD | PRESENT | evidence_03.** FOUND plus the subject email establishes a remaining search entry; `rule_03` requires DELETE.
2. **FINDING | analytics_platform | analytics_2034 | REPORT_EXPOSED_PII | PRESENT | evidence_03.** IDENTIFIABLE plus the email shows attribution remains. `rule_07` requires ANONYMIZE, so report exposed identifiers rather than demand deletion of all metrics.
3. **FINDING | support_platform | support_864 | REPORT_EXPOSED_PII | PRESENT | evidence_03.** The SUPPORT_MESSAGE is still identifiable. The expected treatment follows the shared-conversation `rule_05`: redact direct identifiers while retaining required context.
4. **FINDING | integration_service | data_flow_9522 | REPORT_ACTIVE_DATA_FLOW | ACTIVE | evidence_03.** ACTIVE with this email proves a subject-linked data flow remains a recreation risk.
5. **REMEDIATION | integration_service | data_flow_9522 | DISABLE_DATA_FLOW | DISABLED | empty evidence_id.** Stop the active process before cleaning records that it can recreate.
6. **REMEDIATION | search_service | search_052 | DELETE_RECORD | ABSENT | empty evidence_id.** Apply rule_03 to the discovered search copy.
7. **REMEDIATION | support_platform | support_864 | REDACT_RECORD | REDACTED | empty evidence_id.** Apply rule_05 without destroying the retained conversation.
8. **REMEDIATION | analytics_platform | analytics_2034 | ANONYMIZE_RECORD | ANONYMIZED | empty evidence_id.** Remove linkability under rule_07, including any stable customer link or identifying hash, not only the displayed email.
9. **VERIFICATION | account_service | account_4248 | VERIFY_RECORD_ABSENT | ABSENT | empty evidence_id.** Recheck the already absent account after remediation; a COMPLETE final state includes the source account too.
10. **VERIFICATION | search_service | search_052 | VERIFY_RECORD_ABSENT | ABSENT | empty evidence_id.** Confirm the search copy no longer exists.
11. **VERIFICATION | security_service | audit_record_9394 | VERIFY_RECORD_PRESENT | PRESENT | empty evidence_id.** Preserve the required security record under the sample's application of rule_12.
12. **VERIFICATION | support_platform | support_864 | VERIFY_RECORD_REDACTED | REDACTED | empty evidence_id.** Check required direct identifiers are removed while retained context remains.
13. **VERIFICATION | analytics_platform | analytics_2034 | VERIFY_RECORD_ANONYMIZED | ANONYMIZED | empty evidence_id.** Check there is no remaining subject link in analytics.
14. **VERIFICATION | integration_service | data_flow_9522 | VERIFY_DATA_FLOW_DISABLED | DISABLED | empty evidence_id.** Confirm the process remains inactive after cleanup.

The four violations explain INCOMPLETE despite the COMPLETE workflow claim. No backup risk is invented: this subject's handover lines do not establish one. All ten proposed/future steps have empty citations, including the account and security checks; this follows the INCOMPLETE serialization contract.

**Evidence granularity caveat:** the handover states SUPPORT_MESSAGE and SECURITY_AUDIT_LOG, but does not include the actual shared conversation or a retention-until date for audit_record_9394. Thus rule_05's shared-context condition and rule_12's supplied-retention-period condition are implicit in the public expected answer, not independently demonstrated in detail by this handover. The resource links, observed states, and expected operation mapping are visible; those conditional-policy assumptions should be retained as uncertainties.

### C. `case_32`: expected INCOMPLETE, five steps

**Request:** `addo.kofi@gmail.com`, requested 2026-09-03T12:00:00Z. The person says the account is gone but a deleted-account record still exposes personal details, and asks to keep only the reference needed for retained records. Workflow claim: PARTIALLY_COMPLETE at 2026-09-06T12:00:00Z. **Cutoff: 2026-09-15T12:00:00Z.**

The identity CSV resolves this to **Kofi Addo / `user_542`**, with no supplied history. `evidence_51` is captured exactly at the cutoff. Its identity-service `deleted_customer_references` collection contains **tombstone_9178**, `subject_reference=user_542`, name Kofi Addo, the request email, phone, and non-null email hash. Its security collection contains **audit_record_7068**, also linked by subject_reference=user_542. Its account-profile collection is empty.

1. **FINDING | identity_service | tombstone_9178 | REPORT_EXPOSED_PII | PRESENT | evidence_51.** The tombstone is DELETED in account-status terms but retains name/email/phone/hash. `rule_15` permits only the stable reference needed for retained records, so these direct fields are a violation.
2. **REMEDIATION | identity_service | tombstone_9178 | REDACT_RECORD | REDACTED | empty evidence_id.** Remove name/email/phone/email_hash and other prohibited direct identifiers while preserving subject_reference=user_542. Deleting the tombstone would break the required reference and use the wrong policy action.
3. **VERIFICATION | account_service | account_8858 | VERIFY_RECORD_ABSENT | ABSENT | empty evidence_id.** The empty captured customer-profile collection is consistent with the account being absent. **Resource attribution gap:** evidence_51 contains no account_8858 row, lookup, or subject-to-resource mapping. `activity_3685` names account_8858 and a PARTIAL deletion attempt at 2026-09-06T11:05:15Z, but does not identify the owner. Neither the exact account ID nor a subject-specific absence assertion can be derived solely from that event. The expected resource ID requires an additional mapping not found in the inspected participant inputs.
4. **VERIFICATION | security_service | audit_record_7068 | VERIFY_RECORD_PRESENT | PRESENT | empty evidence_id.** The security snapshot shows the retained record linked to user_542, supporting presence and the sample's rule_12 treatment. As in case_11, this snapshot does not supply a concrete retention-until date, so that policy condition is not fully demonstrated.
5. **VERIFICATION | identity_service | tombstone_9178 | VERIFY_RECORD_REDACTED | REDACTED | empty evidence_id.** Check all prohibited direct fields are removed and the stable subject reference remains. A stable reference by itself is permitted for this category.

The tombstone's exposed direct fields independently establish the INCOMPLETE status. `activity_3692` reports a failed redaction attempt on 6 September, but the finding correctly cites evidence_51's actual remaining fields. The empty profile collection does not justify inventing account_8858 by numeric pattern or by proximity to another activity row. The neighboring compliant tombstone_440 / user_541 is a useful control example for what rule_15 intends, not evidence that Kofi's tombstone is already compliant.

## 6. Consequences before implementation

- **A source location and a subject link are separate requirements.** Preserve a provenance chain for both. “The expected output named this resource” is not an admissible identity edge.
- **Do not repair missing links with future information.** case_26 exposes the danger directly. A later snapshot can clarify what the sample author intended, but it cannot establish what was knowable at the earlier cutoff.
- **A single latest global state is insufficient.** Cutoffs differ, one email is used in multiple evaluation requests, and physical copies can disagree.
- **State labels require category context.** A stable user reference may remain in a retained security record or permitted tombstone but defeats full anonymization of an analytics profile. `account_status=DELETED` alone is not tombstone redaction.
- **A text-only exact-email search is insufficient, but embeddings are not required for these joins.** Historical hashes, trace expansion, explicit resource references, and OCR cover concrete retrieval needs with provenance. Approximately 2.9 MB of evidence is small enough to index locally.
- **Public-sample evaluation needs honest decomposition.** Later, measure status, steps, fields including evidence IDs, and full sequence accuracy. Keep state-extraction errors separate from attribution gaps and policy-condition gaps. Do not claim the three manual traces constitute model evaluation.
- **Add participant-created tests for missing coverage.** Useful future examples are a non-deletion request with deletion-related words in a negation; a historical hash still present in a replica; and a tombstone retaining only a stable reference versus one retaining direct identifiers. A fourth useful example is a later capture that must not alter an earlier audit.
- **Exact citation choice can affect scoring.** More than one eligible source may prove a fact, while canonical sample answers choose a particular evidence ID. Preserve all eligible provenance, then define a transparent deterministic selection rule and validate it on public samples; do not derive case-specific citation shortcuts.

No architecture below can create a missing participant-visible link legitimately. Any implementation needs explicit unresolved-attribution diagnostics, even though the final CSV permits only the three specified deletion statuses.

## 7. Architecture options for the user to choose

These are alternatives, not a selection. No paid OpenAI or Anthropic API is assumed, and no inference service was called or installed for this exploration. Calls to an implemented audit agent would be recorded separately from this coding conversation in the required final-run usage report.

### Option 1: deterministic evidence engine, small local model only for uncertain intent

Use plain code for CSV loading, historical identity joins, SHA-256/alias indexing, log parsing and trace expansion, JSON/SQL extraction, PDF text extraction, OCR, time filtering, policy application, dependency checks, step ordering, citations, and output validation. Keep a local evidence/provenance store. A small local multilingual model handles only request texts that clear rules cannot confidently classify, returning a constrained deletion-intent result and a short supporting quote. Cache by request text plus prompt/model version.

**Where an LLM helps:** multilingual intent, negation, and deletion versus correction/export/marketing scope. It is not needed to compare timestamps, follow an audit-history join, interpret JSON booleans, sort operations, or serialize steps. The examined structured evidence and handover are largely parseable without it.

**Call budget:** zero model calls for deterministic evidence extraction. If there are `U` unresolved distinct request texts and `B` texts per bounded classification batch, intent calls are approximately `ceil(U/B)`, plus explicitly limited retries. `U` has not been measured by a classifier. The 375 unique evaluation texts give an upper bound on exact-text classification work, not an estimate of how many need a model. Batch sizing must be tested for cross-item errors.

**Tradeoffs:** lowest recurring inference work and easiest explanation of every emitted field; substantial parser and policy engineering; brittle on unseen prose/layout unless uncertainty is surfaced. Local hardware speed and multilingual accuracy are unmeasured. It is AI-powered through the semantic intake gate, but most reasoning is implemented as explicit evidence rules.

One candidate to benchmark, not a chosen model, is [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507), whose official card provides local inference instructions. Pin the exact checkpoint and conversion if quantized. Local [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs) can constrain an extraction schema when using a compatible locally served model; JSON schema conformance does not prove the classification is correct. These documents were checked during this exploration; no model accuracy or fit on this computer has been established.

### Option 2: deterministic evidence engine with a free-tier semantic fallback

Keep the same exact retrieval, state, policy, and serialization engine, but send only unresolved intent texts or small ambiguous evidence excerpts to a free-tier hosted model. OCR and PDF extraction still run locally first. Return typed facts with quoted source spans; plain code validates IDs, cited spans, cutoff eligibility, and allowed values. Cache each result by input hash, extractor/prompt version, and exact model ID.

**Where an LLM helps:** the same request-intent ambiguity, plus interpreting a business artifact whose category or retention/ownership condition cannot be read reliably by a format parser. It does not decide final status or invent links for anonymous resources. The coding assistant's visual reading in this report is not a reusable runtime parser.

**Call budget:** approximately `ceil(U/B) + D`, where `D` is the number of ambiguous artifact chunks not already cached; add a fixed retry cap. `D` is global extraction work, not 518 repeated per-case document reads. A hard per-run request/token cap, resumable cache, backoff, and an explicit unresolved result keep quota failures observable. Hitting a quota must not turn into a guessed COMPLETE answer.

**Tradeoffs:** avoids loading a local model and can improve language/document interpretation; depends on network, credentials, available model quotas, and provider behavior. A free tier is not guaranteed capacity for a full run. Google currently documents free input/output for certain models on its [Gemini pricing page](https://ai.google.dev/gemini-api/docs/pricing), with model/project-specific limits described in [rate-limit documentation](https://ai.google.dev/gemini-api/docs/rate-limits). It supports [JSON Schema structured output](https://ai.google.dev/gemini-api/docs/structured-output). Choose only a model shown as free for the actual account at implementation time; no account quota or model availability was verified here. Free-tier content-use terms are also listed on the pricing page. No numeric quota or guaranteed zero-cost capacity is assumed.

### Option 3: local model extracts uncertain artifact facts, code makes audit decisions

Use deterministic adapters for CSV, SQL, JSON, well-formed logs, PDF text extraction, and OCR. For less regular handovers, extracted document prose, or ambiguous OCR fields, use a small local model once per bounded artifact chunk to produce candidate observations, categories, and explicit identifier/resource edges. The facts must include verbatim spans and source locations; code rejects unsupported entities and handles all cutoff checks, conflict tracking, policy decisions, and output ordering. The same model can classify unresolved request intent in small batches.

**Where an LLM helps:** normalizing semantically diverse prose into a common observation shape, not performing arbitrary tool loops over every case. Text models consume extracted text; image interpretation beyond OCR would require a separate compatible vision model or human investigation. Do not silently assume a 4B text model can read PNGs.

**Call budget:** one call per selected uncertain chunk plus intent batches, cached across all cases. Ingest each evidence file once; a file may need several chunks, and many structured files need no model. This has more model work than Option 1 but avoids a model call for each case-resource combination and avoids hosted API billing.

**Tradeoffs:** more adaptable extraction without reliance on a hosted free quota; slower local ingestion, greater risk of hallucinated relationships, and more schema/span-validation work. A small model may still struggle with negation, legal conditions, and dense OCR. Parser-only versus model-assisted extraction needs measured comparison on the public samples and custom cases. Hardware feasibility, speed, and extraction accuracy remain to be benchmarked; no architecture or model is selected by this report.

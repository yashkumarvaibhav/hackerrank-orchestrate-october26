# Data fixes: every changed prediction

Baseline: `8d9e2d6`, output SHA-256 `ca3ee1828ffc8d28392d22fc04a23a7d61f32094891870d434ba9ff05d1da5e9`.
New output SHA-256: `39b68d4aff1dfb9dfbf1999c16d28558f02b1e2fbb3b723f4a8be5fa1952af71`.

Changed rows: 8; unchanged rows: 510. No statuses changed. Every semantic step delta is confined to a resource whose reconstructed state/category or existing future-retention obligation changed under one of the two fixes. Existing steps are retained and numbered consecutively; full before/after arrays are in `data_fix_changes.json`.

Legal records are `LEGAL_HOLD_RECORD` under rule_13. Their supplied `retained_until` deadline is evaluated at audit_at when no explicit legal_hold_active flag is supplied; an explicit flag takes precedence. Present held records need a presence check. COMPLETE checks cite current evidence; INCOMPLETE checks describe future verification and therefore have an empty citation.

The log fix removes exactly one wrapper quote pair before unescaping. On evidence_25 line 24, this preserves message_text="[REDACTED]" instead of the malformed prior value. All 433 affected parsed log lines were compared; two analytics observations also change, but neither affects any selected reconstructed case state.

## case_220

Status: INCOMPLETE → INCOMPLETE. Audit cutoff: `2026-07-03T08:00:00Z`.

- Removed: none.
- Added step 7:
```json
{"evidence_id": "", "operation": "VERIFY_RECORD_PRESENT", "phase": "VERIFICATION", "resource_id": "legal_hold_4961", "state": "PRESENT", "step_no": 7, "system_id": "legal_service"}
```
- Existing-step renumbering: 7→8, 8→9.

Supporting participant evidence:

- `evidence_21` — `evidence/logs/operations_stream_eu_central_20260705.log` at `lines:59,63 (same trace tr-2637487)` (ownership_only): LEGAL_HOLD_RECORD / NOT_ASSERTED; observed `2026-07-03T07:57:01Z`, captured `2026-07-05T07:54:27Z`; subject tokens user:user_218. The late capture supplies pre-existing relaxed ownership only; this blank-citation future check asserts no current state.

## case_261

Status: INCOMPLETE → INCOMPLETE. Audit cutoff: `2026-06-13T11:00:00Z`.

- Removed: none.
- Added step 7:
```json
{"evidence_id": "", "operation": "VERIFY_RECORD_PRESENT", "phase": "VERIFICATION", "resource_id": "legal_hold_8017", "state": "PRESENT", "step_no": 7, "system_id": "legal_service"}
```
- Existing-step renumbering: 7→8.

Supporting participant evidence:

- `evidence_24` — `evidence/databases/customer_data_read_replica_20260613.sql` at `customer_data_primary/15` (service): LEGAL_HOLD_RECORD / PRESENT; observed `2026-06-13T11:00:00Z`, captured `2026-06-13T11:00:00Z`; subject tokens user:user_259; retained_until=2033-12-31T23:59:59Z. Both timestamps are at or before audit_at.
- `evidence_24` — `evidence/databases/customer_data_read_replica_20260613.sql` at `customer_data_read_replica/17` (customer_data_read_replica): LEGAL_HOLD_RECORD / PRESENT; observed `2026-06-13T11:00:00Z`, captured `2026-06-13T11:00:00Z`; subject tokens user:user_259; retained_until=2033-12-31T23:59:59Z. Both timestamps are at or before audit_at.

## case_264

Status: COMPLETE → COMPLETE. Audit cutoff: `2026-06-08T10:00:00Z`.

- Removed: none.
- Added step 3:
```json
{"evidence_id": "evidence_25", "operation": "VERIFY_RECORD_REDACTED", "phase": "VERIFICATION", "resource_id": "support_9996", "state": "REDACTED", "step_no": 3, "system_id": "support_platform"}
```
- Existing-step renumbering: 3→4, 4→5.

Supporting participant evidence:

- `evidence_25` — `evidence/logs/cloud_runtime_export_us_west_20260608.log` at `line:24` (service): SUPPORT_MESSAGE / REDACTED; observed `2026-06-08T09:51:47Z`, captured `2026-06-08T09:58:28Z`; subject tokens user:user_262. Both timestamps are at or before audit_at.

## case_432

Status: INCOMPLETE → INCOMPLETE. Audit cutoff: `2026-03-20T08:00:00Z`.

- Removed: none.
- Added step 7:
```json
{"evidence_id": "", "operation": "VERIFY_RECORD_PRESENT", "phase": "VERIFICATION", "resource_id": "legal_hold_438", "state": "PRESENT", "step_no": 7, "system_id": "legal_service"}
```
- Existing-step renumbering: 7→8.

Supporting participant evidence:

- `evidence_40` — `evidence/records/customer_data_snapshot_bundle_20260322.json` at `snapshots/6/records/0` (ownership_only): LEGAL_HOLD_RECORD / NOT_ASSERTED; observed `2026-03-20T08:00:00Z`, captured `2026-03-22T08:00:00Z`; subject tokens user:user_430. The late capture supplies pre-existing relaxed ownership only; this blank-citation future check asserts no current state.

## case_460

Status: INCOMPLETE → INCOMPLETE. Audit cutoff: `2026-03-05T12:00:00Z`.

- Removed: none.
- Added step 3:
```json
{"evidence_id": "", "operation": "VERIFY_RECORD_PRESENT", "phase": "VERIFICATION", "resource_id": "legal_hold_5622", "state": "PRESENT", "step_no": 3, "system_id": "legal_service"}
```
- Existing-step renumbering: 3→4, 4→5.

Supporting participant evidence:

- `evidence_43` — `evidence/databases/customer_data_reporting_replica_20260305.sql` at `customer_data_primary/16` (service): LEGAL_HOLD_RECORD / PRESENT; observed `2026-03-05T12:00:00Z`, captured `2026-03-05T12:00:00Z`; subject tokens user:user_458; retained_until=2033-12-31T23:59:59Z. Both timestamps are at or before audit_at.
- `evidence_43` — `evidence/databases/customer_data_reporting_replica_20260305.sql` at `customer_data_reporting_replica/17` (customer_data_reporting_replica): LEGAL_HOLD_RECORD / PRESENT; observed `2026-03-05T12:00:00Z`, captured `2026-03-05T12:00:00Z`; subject tokens user:user_458; retained_until=2033-12-31T23:59:59Z. Both timestamps are at or before audit_at.

## case_473

Status: INCOMPLETE → INCOMPLETE. Audit cutoff: `2026-02-23T10:00:00Z`.

- Removed: none.
- Added step 6:
```json
{"evidence_id": "", "operation": "VERIFY_RECORD_PRESENT", "phase": "VERIFICATION", "resource_id": "legal_hold_4743", "state": "PRESENT", "step_no": 6, "system_id": "legal_service"}
```
- Existing-step renumbering: 6→7, 7→8.

Supporting participant evidence:

- `evidence_45` — `evidence/records/customer_data_snapshot_bundle_20260223.json` at `snapshots/6/records/0` (service): LEGAL_HOLD_RECORD / PRESENT; observed `2026-02-23T10:00:00Z`, captured `2026-02-23T10:00:00Z`; subject tokens user:user_471; retained_until=2033-12-31T23:59:59Z. Both timestamps are at or before audit_at.

## case_505

Status: INCOMPLETE → INCOMPLETE. Audit cutoff: `2026-02-08T07:00:00Z`.

- Removed: none.
- Added step 6:
```json
{"evidence_id": "", "operation": "VERIFY_RECORD_PRESENT", "phase": "VERIFICATION", "resource_id": "legal_hold_2227", "state": "PRESENT", "step_no": 6, "system_id": "legal_service"}
```
- Existing-step renumbering: 6→7, 7→8.

Supporting participant evidence:

- `evidence_47` — `evidence/databases/customer_data_reporting_replica_20260208.sql` at `customer_data_primary/15` (service): LEGAL_HOLD_RECORD / PRESENT; observed `2026-02-08T07:00:00Z`, captured `2026-02-08T07:00:00Z`; subject tokens user:user_503; retained_until=2033-12-31T23:59:59Z. Both timestamps are at or before audit_at.
- `evidence_47` — `evidence/databases/customer_data_reporting_replica_20260208.sql` at `customer_data_reporting_replica/16` (customer_data_reporting_replica): LEGAL_HOLD_RECORD / PRESENT; observed `2026-02-08T07:00:00Z`, captured `2026-02-08T07:00:00Z`; subject tokens user:user_503; retained_until=2033-12-31T23:59:59Z. Both timestamps are at or before audit_at.

## case_511

Status: INCOMPLETE → INCOMPLETE. Audit cutoff: `2026-02-08T07:00:00Z`.

- Removed: none.
- Added step 4:
```json
{"evidence_id": "", "operation": "VERIFY_RECORD_PRESENT", "phase": "VERIFICATION", "resource_id": "legal_hold_4887", "state": "PRESENT", "step_no": 4, "system_id": "legal_service"}
```
- Existing-step renumbering: 4→5.

Supporting participant evidence:

- `evidence_47` — `evidence/databases/customer_data_reporting_replica_20260208.sql` at `customer_data_primary/16` (service): LEGAL_HOLD_RECORD / PRESENT; observed `2026-02-08T07:00:00Z`, captured `2026-02-08T07:00:00Z`; subject tokens user:user_509; retained_until=2033-12-31T23:59:59Z. Both timestamps are at or before audit_at.
- `evidence_47` — `evidence/databases/customer_data_reporting_replica_20260208.sql` at `customer_data_reporting_replica/17` (customer_data_reporting_replica): LEGAL_HOLD_RECORD / PRESENT; observed `2026-02-08T07:00:00Z`, captured `2026-02-08T07:00:00Z`; subject tokens user:user_509; retained_until=2033-12-31T23:59:59Z. Both timestamps are at or before audit_at.


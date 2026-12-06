# FIN-03 + Provisional V1 recovery — manual SSMS sequence (PriceTrack_Dev)

**Do not run APPLY scripts until read-only previews match expectations. Take a full database backup before any migration.**

## Opportunity 07 scope

- Case ID: `db782c22-9dfd-5746-9a6b-ef1ed00ef714`
- Proposal: `PT5A-2026-0007`
- Blocked Provisional V1: `3BE140B0-3F04-48D7-BEAA-74BCA3849BEB`

## Preconditions

1. Full **database backup** (or validated restore point).
2. Review application changes (`version_abandon.py`, `approval_submission.py`) in the same release.
3. **Bulk FIN-03 is prohibited** until Opportunity 07 Live verification succeeds.

## Execution order

### Inspection (read-only)

1. `step6g_p3_abandon_unsubmitted_provisional_preview.sql` — trigger definitions, FKs, version triggers, Opp 07 abandon eligibility.
2. `local_dev_version_abandon_dependency_inspection.sql` — FK delete order, child tables, immutability triggers, documented abandon sequence.
3. `local_dev_pricing_version_recovery_inspection.sql` — indexes, constraints, `next_capture_version_number`.
4. `local_dev_working_draft_fin03_assumptions_preview.sql` — FIN-03 mismatch vs aligned drafts (saved metadata preserved when aligned).
5. `local_dev_vertical_gm_master_inspection.sql` — FIN-07 (quote only).

### Schema (reviewed P3 migration)

6. `step6g_p3_abandon_unsubmitted_provisional_apply.sql` — set `@CONFIRM_APPLY = 1`.
   - Deploys `fn_pt_abandon_session_authorized`, `fn_provisional_snapshot_incomplete`, `fn_p3_abandon_contract_active`, `TR_version_provisional_result_guard` (UPDATE immutable; DELETE-only abandon with **P3_CONTRACT_V2** in trigger body), `TR_pricing_version_delete_guard`, **`pt.sp_abandon_unsubmitted_provisional_capture`**.
   - Grant `EXECUTE` on the procedure only to the application DB principal (do not grant broad DELETE).
   - Re-run dependency inspection; confirm `fn_p3_abandon_contract_active() = 1`.

### FIN-03 single-case data correction

7. `local_dev_working_draft_fin03_assumptions_apply.sql` — **`@Execute = 0`** (no DDL/DML), review output.
8. Same script — **`@Execute = 1`**; record `backup_batch_id` and `applied_updated_at_token`.

### Application (Live)

9. **Save Draft** on Opportunity 07 (new `saved_revision` required for capture key after FIN-03 cleared save metadata on mismatch correction only).
10. Submit-preview — confirm complete financial snapshot and governance routing.
11. **Confirmed submit** — expect abandon audit + **physical V1** + Submitted + approval request + notifications.

### Verification (SQL)

12. Confirm:
    - `pricing_version.version_number = 1`, `version_status = Submitted`
    - `version_financial_result` and complete provisional/final snapshot payloads
    - `approval_request` row (`approval_request_id`, `status`)
    - `case_event` type `ProvisionalCaptureAbandoned` with version_id, blockers, actor
    - `notification_event` rows for the case/version

### Rollback (if needed)

13. `local_dev_working_draft_fin03_assumptions_rollback.sql` — dry-run, then execute with `backup_batch_id`. Compares `working_draft.updated_at` to **`applied_updated_at`** from apply. Marks rolled-back rows via **UPDATE OUTPUT** (exact backup_ids only). Legacy batches without `applied_updated_at` require **`@Force = 1`**. Restored drafts receive a **new `updated_at` audit stamp** (not the pre-apply value).

## Bulk (after Opportunity 07 success only)

14. `local_dev_working_draft_fin03_assumptions_bulk_apply.sql` — `@ConfirmBulk`, `@AcknowledgeProposalList`, then `@Execute`.

## Architecture summary

| Mechanism | Role |
|-----------|------|
| `fn_p3_abandon_contract_active()` | Application verifies deployed P3 contract (not string search). |
| `TR_version_provisional_result_guard` | UPDATE always immutable; DELETE only with session context + eligibility + **incomplete** snapshot. |
| `TR_pricing_version_delete_guard` | No `pricing_version` DELETE except authorized abandon. |
| `allocate_capture_version_number` | First promoted capture stays V1 when no Submitted/Approved/Returned row exists. |
| FIN-03 apply | Updates only bench/revision **mismatches**; dry-run performs zero writes. |

**Not fixed** until Opportunity 07 confirmed submit is physical **V1** with full approval workflow in Live.
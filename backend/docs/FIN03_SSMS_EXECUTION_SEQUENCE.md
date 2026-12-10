# FIN-03 + Provisional V1 recovery — SSMS execution sequence

**Do not run destructive APPLY on `PriceTrack_Dev` until the disposable integration copy passes mandatory SQL tests and documented application checks.**

## Single-case verification target (no captured versions)

| Field | Value |
|-------|--------|
| Proposal | `PT5A-2026-0003` |
| Case ID | Resolve from `local_dev_working_draft_fin03_assumptions_preview.sql` (paste into single-case apply `@CaseId`) |

Use **Opportunity 03** for the first clean FIN-03 + confirmed submit path (no blocked Provisional V1).

## Provisional V1 recovery reference (Opportunity 07)

| Field | Value |
|-------|--------|
| Case ID | `db782c22-9dfd-5746-9a6b-ef1ed00ef714` |
| Proposal | `PT5A-2026-0007` |
| Blocked Provisional V1 | `3BE140B0-3F04-48D7-BEAA-74BCA3849BEB` |

P3 disposable integration tests still use Opp 07 as the abandon fixture. Application confirmed submit now invokes guarded P3 abandon inside the same transaction as capture when eligible.

---

## Phase A — Read-only inspection (`PriceTrack_Dev`)

1. `step6g_p3_abandon_unsubmitted_provisional_preview.sql`
2. `local_dev_version_abandon_dependency_inspection.sql`
3. `local_dev_p3_permission_inspection.sql` — `HAS_PERMS_BY_NAME`, explicit vs inherited DELETE
4. `local_dev_provisional_v1_recovery_inspection.sql`
5. `local_dev_working_draft_fin03_assumptions_preview.sql`
6. `local_dev_vertical_gm_master_inspection.sql`

---

## Phase B — Full backup and disposable copy

### B1. Backup `PriceTrack_Dev` (SSMS)

1. SSMS → Databases → `PriceTrack_Dev` → **Tasks** → **Back Up…**
2. **Backup type:** Full  
3. **Destination:** new file, e.g. `D:\SQLBackups\PriceTrack_Dev_pre_P3_FIN03_YYYYMMDD.bak`  
4. **Options:** Verify backup when finished (recommended).  
5. Record backup path and time.

### B2. Restore as `PriceTrack_P3_Integration_Test` (separate files)

1. **Tasks** → **Restore** → **Database…**
2. **Device** → add the `.bak` from B1.
3. **Destination:** database name `PriceTrack_P3_Integration_Test` (must not overwrite `PriceTrack_Dev`).
4. **Files** → relocate all data/log files to **new paths** (not the live Dev files).
5. Restore with **RECOVERY**.
6. Confirm: `SELECT DB_NAME()` on the new database connection = `PriceTrack_P3_Integration_Test`.

---

## Phase C — P3 on disposable copy only

7. Open `step6g_p3_abandon_unsubmitted_provisional_apply.sql` on **`PriceTrack_P3_Integration_Test`**.
   - Set `@AllowDisposableIntegrationTarget = 1`
   - Set `@CONFIRM_APPLY = 1`
   - Execute (review output: `contract_active = 1`).
8. Re-run `local_dev_p3_permission_inspection.sql` on the copy (read-only).
   - Manually `GRANT EXECUTE ON pt.sp_abandon_unsubmitted_provisional_capture TO [AppLogin]` on the copy for application tests only.

---

## Phase D — Mandatory SQL integration tests (disposable copy)

9. `step6g_p3_integration_test_disposable.sql` on **`PriceTrack_P3_Integration_Test`**
   - `@CONFIRM_RUN = 0` — preview result rows  
   - `@CONFIRM_RUN = 1` — mandatory tests; **overall FAIL** if any mandatory **FAIL** or mandatory **SKIP**
10. Confirm mandatory **PASS** includes:
    - Opp 07 fixture present and abandon-eligible  
    - Abandon removes header + children before rollback; rollback restores counts + snapshot hashes  
    - Unauthorized DELETE → **51011** (session context cleared first)  
    - SP without transaction → **59208**  
    - Immutable UPDATE → **51011**

---

## Phase E — FIN-03 on disposable copy

11. `local_dev_working_draft_fin03_assumptions_apply.sql` — `@AllowDisposableIntegrationTarget = 1`, `@Execute = 0` (no writes)  
12. Same — `@Execute = 1` on a **test** case if desired; record `backup_batch_id`  
13. `local_dev_working_draft_fin03_assumptions_rollback.sql` — dry-run then execute with token match  

---

## Phase F — Application-level integration (disposable copy)

14. Point Live/preview API connection at the disposable database (controlled test environment only).
15. Save Draft → submit-preview → confirmed submit for **Opportunity 03** (or disposable test case).
16. Verify **physical V1**, complete financial snapshot, approval request, reviewer notifications.
17. When abandon runs on Opp 07-style fixtures, verify `ProvisionalCaptureAbandoned` in `pt.case_event.details_json` (version_id in JSON audit only — **no** `case_event.version_id` FK to deleted row if column exists).

SQL-only tests do **not** replace Phase F. Integration script marks app-level rows as **SKIP** until you complete Phase F manually.

---

## Phase G — Production `PriceTrack_Dev` (only after Phases D–F succeed)

18. Backup `PriceTrack_Dev` again immediately before migration.
19. `step6g_p3_abandon_unsubmitted_provisional_apply.sql` on **`PriceTrack_Dev`** (`@AllowDisposableIntegrationTarget = 0`, `@CONFIRM_APPLY = 1`).
20. `GRANT EXECUTE` on `pt.sp_abandon_unsubmitted_provisional_capture` to production app principal (permission inspection).
21. `local_dev_working_draft_fin03_assumptions_preview.sql` — locate `case_id` for `PT5A-2026-0003`.
22. `local_dev_working_draft_fin03_assumptions_apply.sql` — dry-run then `@Execute = 1` for **Opportunity 03** only (`@ProposalExpected = PT5A-2026-0003`).
23. **Save Draft** (new `saved_revision`).
24. Submit-preview (read-only) → **confirmed V1 submit**.
25. SQL verify: V1 Submitted, financial results, approval, audit event, notifications.

### Rollback (production)

26. `local_dev_working_draft_fin03_assumptions_rollback.sql` with `backup_batch_id` (OUTPUT-marked rows only).

### Bulk FIN-03 (seven Draft opportunities — after Opp 03 single-case succeeds)

27. **Prohibited** until Opportunity **03** Live verified submit succeeds and a fresh full backup exists.
28. `local_dev_working_draft_fin03_assumptions_bulk_apply.sql` — default flags (`@ConfirmBulk = 0`, `@Execute = 0`): review inventory only.
29. Set `@ConfirmBulk = 1`, `@AcknowledgeProposalList = 1`, keep `@Execute = 0`: confirm **eligible_drafts_requiring_correction = 7** (locked list **0001, 0002, 0004, 0005, 0007, 0008, 0009**; `case_status` **Draft** only; **0003** already corrected; **0006** aligned; **0010–0015** out of scope).
30. Set `@Execute = 1` only when step 29 matches; record `backup_batch_id` and `applied_updated_at_token`.
31. Per opportunity: **Save Draft** (new `saved_revision`) before submit-preview / confirmed submit.
32. `local_dev_provisional_v1_recovery_inspection.sql` — read-only posture for Provisional V1 rows (0001, 0002, 0004, 0005, 0007, 0008) before resubmit on cases with existing captures.

---

## Architecture reminders

| Item | Rule |
|------|------|
| Recovery entry | `EXEC pt.sp_abandon_unsubmitted_provisional_capture` inside caller `price_transaction` |
| Version allocation | `allocate_capture_version_number` → **V1** when no promoted version and no occupying rows; **no silent V2** bypass |
| SESSION_CONTEXT | Trigger cooperation only inside SP; not standalone authorization |
| Audit | `ProvisionalCaptureAbandoned` stores abandoned `version_id` in `details_json` before delete |
| FK guards | SP denies abandon when `case_event.version_id` or `supersedes_version_id` dependencies exist |
| Submit-preview | Read-only — **no** provisional abandon |

**Not fixed in Live** until you verify Opportunity **03** (then bulk-affected cases) **physical V1** submit on production with full workflow.
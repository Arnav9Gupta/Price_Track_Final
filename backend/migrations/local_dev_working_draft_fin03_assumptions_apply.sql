/*
  local_dev_working_draft_fin03_assumptions_apply.sql
  DATA CORRECTION — aligns Editable working drafts to FIN-03 bench policy (0.05) and engine revision label.

  Target: PriceTrack_Dev only. Review preview script output first.

  Impact:
    - Changes working_draft content digest → saved_revision no longer valid until explicit Save Draft.
    - Does NOT modify pt.version_provisional_result.preview_json (immutable).
    - Does NOT create V2 or delete blocked Provisional rows.

  Rollback: restore bench_loading_pct / calculation_revision from preview export (not automated).
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59101, N'This script must run on PriceTrack_Dev only.', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    UPDATE wd
    SET
        bench_loading_pct = CAST(0.05 AS decimal(7, 4)),
        calculation_revision = N'STEP6E-APPROVED-CORE-FIN03',
        saved_at = NULL,
        saved_by = NULL,
        saved_revision = NULL,
        updated_at = SYSUTCDATETIME()
    FROM pt.working_draft AS wd
    WHERE wd.draft_status = N'Editable'
      AND (
          wd.bench_loading_pct IS NULL
          OR ABS(CAST(wd.bench_loading_pct AS FLOAT) - 0.05) >= 0.0001
          OR wd.calculation_revision IS NULL
          OR wd.calculation_revision <> N'STEP6E-APPROVED-CORE-FIN03'
      );

    SELECT @@ROWCOUNT AS working_drafts_aligned;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
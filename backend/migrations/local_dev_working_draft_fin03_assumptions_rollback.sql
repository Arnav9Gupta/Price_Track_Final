/*
  local_dev_working_draft_fin03_assumptions_rollback.sql
  Restore working_draft columns from dbo.pt_fin03_assumption_backup.

  Target: PriceTrack_Dev only.
  Default: dry-run (@Execute = 0).

  Concurrency: requires applied_updated_at token from apply (@Force = 0).
  Legacy batches without applied_updated_at require @Force = 1 (manual review).

  working_draft.updated_at is set to SYSUTCDATETIME() after restore (new audit stamp).

  Cursor does not execute this script.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

DECLARE @AllowDisposableIntegrationTarget bit = 0; /* TEST ONLY: allow PriceTrack_P3_Integration_Test */

IF NOT (
    DB_NAME() = N'PriceTrack_Dev'
    OR (
        @AllowDisposableIntegrationTarget = 1
        AND DB_NAME() = N'PriceTrack_P3_Integration_Test'
    )
)
BEGIN
    THROW 59111, N'This script must run on PriceTrack_Dev or the disposable integration copy only.', 1;
END;

IF OBJECT_ID(N'dbo.pt_fin03_assumption_backup', N'U') IS NULL
    THROW 59112, N'Backup table dbo.pt_fin03_assumption_backup does not exist.', 1;

DECLARE @BackupBatchId uniqueidentifier = NULL; /* required: paste from apply output */
DECLARE @Execute bit = 0;
DECLARE @Force bit = 0; /* 1 = allow legacy batches without applied_updated_at (manual review only) */
DECLARE @OperatorNote nvarchar(256) = N'FIN-03 rollback';

IF @BackupBatchId IS NULL
    THROW 59113, N'Set @BackupBatchId to the backup_batch_id from the apply script.', 1;

;WITH candidates AS (
    SELECT
        b.backup_id,
        b.draft_id,
        b.case_id,
        b.bench_loading_pct,
        b.calculation_revision,
        b.saved_at,
        b.saved_by,
        b.saved_revision,
        b.updated_at AS backup_updated_at_before_apply,
        b.applied_updated_at,
        wd.updated_at AS current_updated_at,
        b.rolled_back_at,
        CASE
            WHEN b.rolled_back_at IS NOT NULL THEN N'already_rolled_back'
            WHEN EXISTS (
                SELECT 1
                FROM pt.pricing_version AS pv
                INNER JOIN pt.approval_request AS ar ON ar.version_id = pv.version_id
                WHERE pv.case_id = b.case_id
                  AND pv.version_status IN (N'Submitted', N'Approved', N'Returned')
            ) THEN N'blocked_after_successful_submission'
            WHEN @Force = 0 AND b.applied_updated_at IS NULL THEN N'legacy_backup_requires_force'
            WHEN @Force = 0 AND b.applied_updated_at IS NOT NULL
                 AND wd.updated_at <> b.applied_updated_at THEN N'superseded_by_later_change'
            ELSE N'eligible'
        END AS rollback_eligibility
    FROM dbo.pt_fin03_assumption_backup AS b
    INNER JOIN pt.working_draft AS wd ON wd.draft_id = b.draft_id
    WHERE b.backup_batch_id = @BackupBatchId
)
SELECT
    @Execute AS execute_flag,
    @Force AS force_flag,
    c.*
FROM candidates AS c;

DECLARE @Eligible int;
SELECT @Eligible = COUNT(*)
FROM dbo.pt_fin03_assumption_backup AS b
INNER JOIN pt.working_draft AS wd ON wd.draft_id = b.draft_id
WHERE b.backup_batch_id = @BackupBatchId
  AND b.rolled_back_at IS NULL
  AND NOT EXISTS (
      SELECT 1
      FROM pt.pricing_version AS pv
      INNER JOIN pt.approval_request AS ar ON ar.version_id = pv.version_id
      WHERE pv.case_id = b.case_id
        AND pv.version_status IN (N'Submitted', N'Approved', N'Returned')
  )
  AND (
      ( @Force = 0 AND b.applied_updated_at IS NOT NULL AND wd.updated_at = b.applied_updated_at )
      OR ( @Force = 1 AND b.applied_updated_at IS NOT NULL AND wd.updated_at = b.applied_updated_at )
      OR ( @Force = 1 AND b.applied_updated_at IS NULL )
  );

SELECT @Eligible AS eligible_rows;

IF @Execute = 0
BEGIN
    SELECT N'Dry-run rollback complete. Set @Execute = 1 to restore eligible rows.' AS status;
    RETURN;
END;

IF @Eligible = 0
    THROW 59114, N'No eligible rows to roll back (check superseded_by_later_change, legacy_backup_requires_force, or prior rollback).', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    DECLARE @RestoredBackups TABLE (backup_id uniqueidentifier NOT NULL PRIMARY KEY);

    UPDATE wd
    SET
        bench_loading_pct = b.bench_loading_pct,
        calculation_revision = b.calculation_revision,
        saved_at = b.saved_at,
        saved_by = b.saved_by,
        saved_revision = b.saved_revision,
        updated_at = SYSUTCDATETIME()
    OUTPUT b.backup_id INTO @RestoredBackups (backup_id)
    FROM pt.working_draft AS wd WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN dbo.pt_fin03_assumption_backup AS b ON b.draft_id = wd.draft_id
    WHERE b.backup_batch_id = @BackupBatchId
      AND b.rolled_back_at IS NULL
      AND NOT EXISTS (
          SELECT 1
          FROM pt.pricing_version AS pv
          INNER JOIN pt.approval_request AS ar ON ar.version_id = pv.version_id
          WHERE pv.case_id = b.case_id
            AND pv.version_status IN (N'Submitted', N'Approved', N'Returned')
      )
      AND (
          ( @Force = 0 AND b.applied_updated_at IS NOT NULL AND wd.updated_at = b.applied_updated_at )
          OR ( @Force = 1 AND b.applied_updated_at IS NOT NULL AND wd.updated_at = b.applied_updated_at )
          OR ( @Force = 1 AND b.applied_updated_at IS NULL )
      );

    DECLARE @RowsRestored int = @@ROWCOUNT;

    UPDATE b
    SET
        rolled_back_at = SYSUTCDATETIME(),
        rollback_operator_note = @OperatorNote
    FROM dbo.pt_fin03_assumption_backup AS b
    INNER JOIN @RestoredBackups AS r ON r.backup_id = b.backup_id
    WHERE b.backup_batch_id = @BackupBatchId
      AND b.rolled_back_at IS NULL;

    SELECT
        @RowsRestored AS rows_restored,
        (SELECT COUNT(*) FROM @RestoredBackups) AS backup_rows_marked_rolled_back;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
/*
  local_dev_working_draft_fin03_assumptions_apply.sql
  SINGLE-CASE FIN-03 data correction with dry-run default (@Execute = 0, fully read-only).

  Target: PriceTrack_Dev only.
  Initial scope: PT5A-2026-0003 (no captured pricing versions — resolve @CaseId from preview.sql)

  Cursor does not execute this script.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

DECLARE @AllowDisposableIntegrationTarget bit = 0; /* TEST ONLY: allow PriceTrack_P3_Integration_Test */

IF DB_NAME() = N'PriceTrack_Dev'
   OR (@AllowDisposableIntegrationTarget = 1 AND DB_NAME() = N'PriceTrack_P3_Integration_Test')
    /* allowed */
ELSE
    THROW 59101, N'This script must run on PriceTrack_Dev or the disposable integration copy only.', 1;

/* --- Parameters (edit in SSMS) --- */
DECLARE @CaseId uniqueidentifier = NULL; /* paste case_id for PT5A-2026-0003 from preview.sql */
DECLARE @ProposalExpected nvarchar(64) = N'PT5A-2026-0003';
DECLARE @Execute bit = 0; /* 0 = dry-run (default, no writes); 1 = commit */
DECLARE @Fin03Bench decimal(7, 4) = CAST(0.05 AS decimal(7, 4));
DECLARE @Fin03Revision nvarchar(64) = N'STEP6E-APPROVED-CORE-FIN03';
DECLARE @OperatorNote nvarchar(256) = N'FIN-03 single-case correction';

IF @CaseId IS NULL
    THROW 59102, N'@CaseId is required.', 1;

IF NOT EXISTS (
    SELECT 1
    FROM pt.pricing_case AS pc
    WHERE pc.case_id = @CaseId
      AND (
          @ProposalExpected IS NULL
          OR pc.proposal_number = @ProposalExpected
      )
)
    THROW 59103, N'Case not found or proposal_number mismatch for @CaseId / @ProposalExpected.', 1;

;WITH target AS (
    SELECT
        wd.draft_id,
        wd.case_id,
        wd.bench_loading_pct,
        wd.calculation_revision,
        wd.saved_at,
        wd.saved_by,
        wd.saved_revision,
        wd.updated_at,
        pc.proposal_number
    FROM pt.working_draft AS wd
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = wd.case_id
    WHERE wd.case_id = @CaseId
      AND wd.draft_status = N'Editable'
)
SELECT
    N'DRY-RUN / PREVIEW' AS mode,
    @Execute AS execute_flag,
    t.proposal_number,
    t.case_id,
    t.draft_id,
    t.bench_loading_pct AS current_bench_loading_pct,
    @Fin03Bench AS proposed_bench_loading_pct,
    t.calculation_revision AS current_calculation_revision,
    @Fin03Revision AS proposed_calculation_revision,
    t.saved_at AS current_saved_at,
    CAST(NULL AS datetime2(3)) AS proposed_saved_at,
    t.saved_by AS current_saved_by,
    CAST(NULL AS uniqueidentifier) AS proposed_saved_by,
    t.saved_revision AS current_saved_revision,
    CAST(NULL AS nvarchar(64)) AS proposed_saved_revision,
    t.updated_at AS current_updated_at,
    CASE
        WHEN t.bench_loading_pct IS NULL THEN N'bench_null'
        WHEN t.bench_loading_pct <> @Fin03Bench THEN N'bench_mismatch'
        WHEN t.calculation_revision IS NULL THEN N'revision_null'
        WHEN t.calculation_revision <> @Fin03Revision THEN N'revision_mismatch'
        ELSE N'fin03_aligned'
    END AS fin03_assumption_check,
    CASE
        WHEN t.bench_loading_pct IS NULL
          OR t.bench_loading_pct <> @Fin03Bench
          OR t.calculation_revision IS NULL
          OR t.calculation_revision <> @Fin03Revision
            THEN 1
        ELSE 0
    END AS row_would_change
FROM target AS t;

SELECT
    pv.version_id,
    pv.version_number,
    pv.version_status,
    pv.captured_draft_revision,
    ar.approval_request_id,
    ar.status AS approval_status
FROM pt.pricing_version AS pv
INNER JOIN pt.working_draft AS wd ON wd.draft_id = pv.source_draft_id
LEFT JOIN pt.approval_request AS ar ON ar.version_id = pv.version_id
WHERE wd.case_id = @CaseId
ORDER BY pv.version_number;

DECLARE @ChangeCount int;
SELECT @ChangeCount = COUNT(*)
FROM pt.working_draft AS wd
WHERE wd.case_id = @CaseId
  AND wd.draft_status = N'Editable'
  AND (
      wd.bench_loading_pct IS NULL
      OR wd.bench_loading_pct <> @Fin03Bench
      OR wd.calculation_revision IS NULL
      OR wd.calculation_revision <> @Fin03Revision
  );

SELECT @ChangeCount AS affected_working_draft_rows;

IF @Execute = 0
BEGIN
    SELECT N'Dry-run complete. No DDL/DML. Set @Execute = 1 to commit after review.' AS status;
    RETURN;
END;

IF @ChangeCount = 0
BEGIN
    SELECT N'Nothing to change; commit skipped.' AS status;
    RETURN;
END;

DECLARE @BatchId uniqueidentifier = NEWID();
DECLARE @ApplyToken datetime2(3) = SYSUTCDATETIME();

BEGIN TRY
    BEGIN TRANSACTION;

    /* Backup table DDL is part of the controlled apply transaction (rolls back with failure). */
    IF OBJECT_ID(N'dbo.pt_fin03_assumption_backup', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.pt_fin03_assumption_backup (
        backup_id uniqueidentifier NOT NULL CONSTRAINT DF_pt_fin03_backup_id DEFAULT NEWID(),
        backup_batch_id uniqueidentifier NOT NULL,
        backed_up_at datetime2(3) NOT NULL CONSTRAINT DF_pt_fin03_backed_up_at DEFAULT SYSUTCDATETIME(),
        executed_by_note nvarchar(256) NULL,
        draft_id uniqueidentifier NOT NULL,
        case_id uniqueidentifier NOT NULL,
        bench_loading_pct decimal(7, 4) NULL,
        calculation_revision nvarchar(64) NULL,
        saved_at datetime2(3) NULL,
        saved_by uniqueidentifier NULL,
        saved_revision nvarchar(64) NULL,
        updated_at datetime2(3) NULL,
        applied_updated_at datetime2(3) NULL,
        rolled_back_at datetime2(3) NULL,
        rollback_operator_note nvarchar(256) NULL,
        CONSTRAINT PK_pt_fin03_assumption_backup PRIMARY KEY (backup_id)
    );
        CREATE INDEX IX_pt_fin03_backup_batch ON dbo.pt_fin03_assumption_backup (backup_batch_id);
        CREATE INDEX IX_pt_fin03_backup_draft ON dbo.pt_fin03_assumption_backup (draft_id, backed_up_at DESC);
    END
    ELSE IF COL_LENGTH(N'dbo.pt_fin03_assumption_backup', N'applied_updated_at') IS NULL
    BEGIN
        ALTER TABLE dbo.pt_fin03_assumption_backup ADD applied_updated_at datetime2(3) NULL;
    END;

    INSERT INTO dbo.pt_fin03_assumption_backup (
        backup_batch_id,
        executed_by_note,
        draft_id,
        case_id,
        bench_loading_pct,
        calculation_revision,
        saved_at,
        saved_by,
        saved_revision,
        updated_at
    )
    SELECT
        @BatchId,
        @OperatorNote,
        wd.draft_id,
        wd.case_id,
        wd.bench_loading_pct,
        wd.calculation_revision,
        wd.saved_at,
        wd.saved_by,
        wd.saved_revision,
        wd.updated_at
    FROM pt.working_draft AS wd WITH (UPDLOCK, HOLDLOCK)
    WHERE wd.case_id = @CaseId
      AND wd.draft_status = N'Editable'
      AND (
          wd.bench_loading_pct IS NULL
          OR wd.bench_loading_pct <> @Fin03Bench
          OR wd.calculation_revision IS NULL
          OR wd.calculation_revision <> @Fin03Revision
      );

    DECLARE @RowsUpdated int;

    UPDATE wd
    SET
        bench_loading_pct = @Fin03Bench,
        calculation_revision = @Fin03Revision,
        saved_at = NULL,
        saved_by = NULL,
        saved_revision = NULL,
        updated_at = @ApplyToken
    FROM pt.working_draft AS wd
    WHERE wd.case_id = @CaseId
      AND wd.draft_status = N'Editable'
      AND (
          wd.bench_loading_pct IS NULL
          OR wd.bench_loading_pct <> @Fin03Bench
          OR wd.calculation_revision IS NULL
          OR wd.calculation_revision <> @Fin03Revision
      );

    SET @RowsUpdated = @@ROWCOUNT;

    UPDATE b
    SET applied_updated_at = @ApplyToken
    FROM dbo.pt_fin03_assumption_backup AS b
    INNER JOIN pt.working_draft AS wd ON wd.draft_id = b.draft_id
    WHERE b.backup_batch_id = @BatchId
      AND wd.updated_at = @ApplyToken;

    SELECT
        @RowsUpdated AS rows_updated,
        @BatchId AS backup_batch_id,
        @ApplyToken AS applied_updated_at_token,
        N'Record backup_batch_id for rollback script.' AS next_step;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
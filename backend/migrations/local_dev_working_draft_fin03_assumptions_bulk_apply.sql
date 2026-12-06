/*
  local_dev_working_draft_fin03_assumptions_bulk_apply.sql
  CONTROLLED BULK FIN-03 correction — run only after single-case verification.

  Requires:
    @ConfirmBulk = 1
    @Execute = 1
    @AcknowledgeProposalList = 1 (after reviewing full inventory)

  Cursor does not execute this script.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59121, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @ConfirmBulk bit = 0;
DECLARE @AcknowledgeProposalList bit = 0;
DECLARE @Execute bit = 0;
DECLARE @Fin03Bench decimal(7, 4) = CAST(0.05 AS decimal(7, 4));
DECLARE @Fin03Revision nvarchar(64) = N'STEP6E-APPROVED-CORE-FIN03';
DECLARE @OperatorNote nvarchar(256) = N'FIN-03 bulk correction';

IF @ConfirmBulk = 0 OR @AcknowledgeProposalList = 0
BEGIN
    SELECT
        pc.proposal_number,
        wd.case_id,
        wd.bench_loading_pct,
        wd.calculation_revision,
        wd.saved_revision
    FROM pt.working_draft AS wd
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = wd.case_id
    WHERE wd.draft_status = N'Editable'
    ORDER BY pc.proposal_number;

    SELECT COUNT(*) AS editable_draft_count
    FROM pt.working_draft
    WHERE draft_status = N'Editable';

    THROW 59122, N'Set @ConfirmBulk = 1 and @AcknowledgeProposalList = 1 after reviewing inventory, then re-run.', 1;
END;

IF @Execute = 0
BEGIN
    SELECT COUNT(*) AS rows_that_would_change
    FROM pt.working_draft AS wd
    WHERE wd.draft_status = N'Editable'
      AND (
          wd.bench_loading_pct IS NULL
          OR wd.bench_loading_pct <> @Fin03Bench
          OR wd.calculation_revision IS NULL
          OR wd.calculation_revision <> @Fin03Revision
      );
    SELECT N'Bulk dry-run only. Set @Execute = 1 to commit.' AS status;
    RETURN;
END;

IF OBJECT_ID(N'dbo.pt_fin03_assumption_backup', N'U') IS NULL
    THROW 59123, N'Run single-case apply once to create dbo.pt_fin03_assumption_backup, or create table manually.', 1;

IF COL_LENGTH(N'dbo.pt_fin03_assumption_backup', N'applied_updated_at') IS NULL
    ALTER TABLE dbo.pt_fin03_assumption_backup ADD applied_updated_at datetime2(3) NULL;

DECLARE @BatchId uniqueidentifier = NEWID();
DECLARE @ApplyToken datetime2(3) = SYSUTCDATETIME();

BEGIN TRY
    BEGIN TRANSACTION;

    INSERT INTO dbo.pt_fin03_assumption_backup (
        backup_batch_id, executed_by_note, draft_id, case_id,
        bench_loading_pct, calculation_revision,
        saved_at, saved_by, saved_revision, updated_at
    )
    SELECT
        @BatchId, @OperatorNote, wd.draft_id, wd.case_id,
        wd.bench_loading_pct, wd.calculation_revision,
        wd.saved_at, wd.saved_by, wd.saved_revision, wd.updated_at
    FROM pt.working_draft AS wd WITH (UPDLOCK, HOLDLOCK)
    WHERE wd.draft_status = N'Editable'
      AND (
          wd.bench_loading_pct IS NULL
          OR wd.bench_loading_pct <> @Fin03Bench
          OR wd.calculation_revision IS NULL
          OR wd.calculation_revision <> @Fin03Revision
      );

    UPDATE wd
    SET
        bench_loading_pct = @Fin03Bench,
        calculation_revision = @Fin03Revision,
        saved_at = NULL,
        saved_by = NULL,
        saved_revision = NULL,
        updated_at = @ApplyToken
    FROM pt.working_draft AS wd
    WHERE wd.draft_status = N'Editable'
      AND (
          wd.bench_loading_pct IS NULL
          OR wd.bench_loading_pct <> @Fin03Bench
          OR wd.calculation_revision IS NULL
          OR wd.calculation_revision <> @Fin03Revision
      );

    UPDATE b
    SET applied_updated_at = @ApplyToken
    FROM dbo.pt_fin03_assumption_backup AS b
    INNER JOIN pt.working_draft AS wd ON wd.draft_id = b.draft_id
    WHERE b.backup_batch_id = @BatchId
      AND wd.updated_at = @ApplyToken;

    SELECT @@ROWCOUNT AS rows_updated, @BatchId AS backup_batch_id, @ApplyToken AS applied_updated_at_token;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
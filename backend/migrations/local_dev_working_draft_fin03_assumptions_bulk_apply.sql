/*
  local_dev_working_draft_fin03_assumptions_bulk_apply.sql
  CONTROLLED BULK FIN-03 correction — seven reviewed Draft opportunities only.

  Run single-case apply for PT5A-2026-0003 first (no captured pricing versions).

  Bulk targets (0003 excluded after single-case; 0006 FIN-03 aligned; 0010–0015 out of scope):
    0001, 0002, 0004, 0005, 0007, 0008, 0009

  Requires:
    @ConfirmBulk = 1
    @AcknowledgeProposalList = 1 (after reviewing full inventory)
    @Execute = 1 (commit; default 0 = dry-run after confirms)

  Does not touch resources, additional costs, COLA, scenarios, or pricing_version rows.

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
DECLARE @OperatorNote nvarchar(256) = N'FIN-03 bulk correction (seven Draft opportunities)';
DECLARE @ExpectedEligibleDrafts int = 7;

DECLARE @TargetProposals TABLE (
    proposal_number nvarchar(64) NOT NULL PRIMARY KEY
);

INSERT INTO @TargetProposals (proposal_number)
VALUES
    (N'PT5A-2026-0001'),
    (N'PT5A-2026-0002'),
    (N'PT5A-2026-0004'),
    (N'PT5A-2026-0005'),
    (N'PT5A-2026-0007'),
    (N'PT5A-2026-0008'),
    (N'PT5A-2026-0009');

IF OBJECT_ID(N'tempdb..#Fin03BulkLockedTargets') IS NOT NULL
    DROP TABLE #Fin03BulkLockedTargets;

SELECT
    tp.proposal_number,
    pc.case_id,
    pc.case_status,
    wd.draft_id,
    wd.draft_status,
    wd.bench_loading_pct,
    wd.calculation_revision,
    wd.saved_at,
    wd.saved_by,
    wd.saved_revision,
    wd.updated_at AS working_draft_updated_at,
    CASE
        WHEN pc.case_id IS NULL THEN N'missing_pricing_case'
        WHEN pc.case_status <> N'Draft' THEN N'case_status_not_draft'
        WHEN wd.draft_id IS NULL THEN N'missing_working_draft'
        WHEN wd.draft_status <> N'Editable' THEN N'draft_status_not_editable'
        WHEN wd.bench_loading_pct IS NULL
          OR wd.bench_loading_pct <> @Fin03Bench
          OR wd.calculation_revision IS NULL
          OR wd.calculation_revision <> @Fin03Revision
            THEN N'eligible_assumption_correction'
        ELSE N'fin03_already_aligned'
    END AS bulk_row_classification
INTO #Fin03BulkLockedTargets
FROM @TargetProposals AS tp
LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = tp.proposal_number
LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id;

SELECT
    N'INVENTORY' AS report_section,
    lt.proposal_number,
    lt.case_id,
    lt.case_status,
    lt.draft_id,
    lt.draft_status,
    lt.bench_loading_pct AS current_bench_loading_pct,
    @Fin03Bench AS proposed_bench_loading_pct,
    lt.calculation_revision AS current_calculation_revision,
    @Fin03Revision AS proposed_calculation_revision,
    lt.saved_at AS current_saved_at,
    lt.saved_by AS current_saved_by,
    lt.saved_revision AS current_saved_revision,
    lt.working_draft_updated_at,
    lt.bulk_row_classification,
    CASE WHEN lt.bulk_row_classification = N'eligible_assumption_correction' THEN 1 ELSE 0 END AS row_would_change
FROM #Fin03BulkLockedTargets AS lt
ORDER BY lt.proposal_number;

SELECT
    lt.proposal_number,
    lt.case_id,
    lt.draft_id,
    pvv.version_id,
    pvv.version_number,
    pvv.version_status,
    pvv.submitted_at,
    pvv.captured_draft_revision,
    lt.saved_revision AS current_saved_revision,
    CASE
        WHEN pvv.version_id IS NULL THEN N'no_pricing_version'
        WHEN pvv.captured_draft_revision = lt.saved_revision THEN N'capture_matches_saved_revision'
        ELSE N'capture_revision_differs_from_saved'
    END AS capture_vs_saved_check
FROM #Fin03BulkLockedTargets AS lt
LEFT JOIN pt.pricing_version AS pvv ON pvv.case_id = lt.case_id
WHERE lt.case_id IS NOT NULL
ORDER BY lt.proposal_number, pvv.version_number;

DECLARE @EligibleCount int;
DECLARE @TargetCaseCount int;

SELECT @EligibleCount = COUNT(*)
FROM @TargetProposals AS tp
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = tp.proposal_number
INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
WHERE pc.case_status = N'Draft'
  AND wd.draft_status = N'Editable'
  AND (
      wd.bench_loading_pct IS NULL
      OR wd.bench_loading_pct <> @Fin03Bench
      OR wd.calculation_revision IS NULL
      OR wd.calculation_revision <> @Fin03Revision
  );

SELECT @TargetCaseCount = COUNT(*) FROM @TargetProposals;

SELECT
    @TargetCaseCount AS locked_proposal_count,
    @ExpectedEligibleDrafts AS expected_eligible_drafts,
    @EligibleCount AS eligible_drafts_requiring_correction,
  @ConfirmBulk AS confirm_bulk_flag,
    @AcknowledgeProposalList AS acknowledge_proposal_list_flag,
    @Execute AS execute_flag;

IF @ConfirmBulk = 0 OR @AcknowledgeProposalList = 0
BEGIN
    THROW 59122,
        N'Set @ConfirmBulk = 1 and @AcknowledgeProposalList = 1 after reviewing inventory, then re-run.',
        1;
END;

IF @EligibleCount <> @ExpectedEligibleDrafts
BEGIN
    DECLARE @CountMsg nvarchar(400) =
        N'Expected exactly '
        + CAST(@ExpectedEligibleDrafts AS nvarchar(10))
        + N' eligible Draft/Editable drafts requiring FIN-03 correction; found '
        + CAST(@EligibleCount AS nvarchar(10))
        + N'. Stop and review inventory — do not bulk apply.';
    THROW 59124, @CountMsg, 1;
END;

IF @Execute = 0
BEGIN
    SELECT
        wd.draft_id,
        pc.proposal_number,
        pc.case_id,
        wd.bench_loading_pct,
        wd.calculation_revision,
        wd.saved_revision
    FROM pt.working_draft AS wd
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = wd.case_id
    INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
    WHERE pc.case_status = N'Draft'
      AND wd.draft_status = N'Editable'
      AND (
          wd.bench_loading_pct IS NULL
          OR wd.bench_loading_pct <> @Fin03Bench
          OR wd.calculation_revision IS NULL
          OR wd.calculation_revision <> @Fin03Revision
      )
    ORDER BY pc.proposal_number;

    SELECT N'Bulk dry-run only. Eligible count matches expected. Set @Execute = 1 to commit.' AS status;
    RETURN;
END;

DECLARE @BatchId uniqueidentifier = NEWID();
DECLARE @ApplyToken datetime2(3) = SYSUTCDATETIME();
DECLARE @RowsUpdated int;

BEGIN TRY
    BEGIN TRANSACTION;

    /* Backup table DDL is part of the controlled bulk apply transaction (rolls back with failure). */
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
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = wd.case_id
    INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
    WHERE pc.case_status = N'Draft'
      AND wd.draft_status = N'Editable'
      AND (
          wd.bench_loading_pct IS NULL
          OR wd.bench_loading_pct <> @Fin03Bench
          OR wd.calculation_revision IS NULL
          OR wd.calculation_revision <> @Fin03Revision
      );

    IF @@ROWCOUNT <> @ExpectedEligibleDrafts
    BEGIN
        DECLARE @BackupMsg nvarchar(400) =
            N'Backup row count '
            + CAST(@@ROWCOUNT AS nvarchar(10))
            + N' does not match expected '
            + CAST(@ExpectedEligibleDrafts AS nvarchar(10))
            + N'; transaction rolled back.';
        THROW 59125, @BackupMsg, 1;
    END;

    UPDATE wd
    SET
        bench_loading_pct = @Fin03Bench,
        calculation_revision = @Fin03Revision,
        saved_at = NULL,
        saved_by = NULL,
        saved_revision = NULL,
        updated_at = @ApplyToken
    FROM pt.working_draft AS wd
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = wd.case_id
    INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
    WHERE pc.case_status = N'Draft'
      AND wd.draft_status = N'Editable'
      AND (
          wd.bench_loading_pct IS NULL
          OR wd.bench_loading_pct <> @Fin03Bench
          OR wd.calculation_revision IS NULL
          OR wd.calculation_revision <> @Fin03Revision
      );

    SET @RowsUpdated = @@ROWCOUNT;

    IF @RowsUpdated <> @ExpectedEligibleDrafts
    BEGIN
        DECLARE @UpdateMsg nvarchar(400) =
            N'Working draft UPDATE row count '
            + CAST(@RowsUpdated AS nvarchar(10))
            + N' does not match expected '
            + CAST(@ExpectedEligibleDrafts AS nvarchar(10))
            + N'; transaction rolled back.';
        THROW 59126, @UpdateMsg, 1;
    END;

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
        N'Record backup_batch_id and applied_updated_at_token for rollback script.' AS next_step;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
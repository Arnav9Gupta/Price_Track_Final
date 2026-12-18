/*
  APPLY — reclassify legacy incomplete Base scenarios to LegacyBase (PriceTrack_Dev only).
  Default: @DryRun = 1 (no COMMIT). Set @DryRun = 0 AND @OperatorConfirm = 1 to commit.
  Does NOT modify totals, revisions, resources, or pricing versions.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;
IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    RAISERROR(N'Run only on PriceTrack_Dev', 16, 1);
    RETURN;
END;

DECLARE @DryRun BIT = 1;
DECLARE @OperatorConfirm BIT = 0;

IF @DryRun = 0 AND @OperatorConfirm = 0
BEGIN
    RAISERROR(N'Set @OperatorConfirm = 1 to commit', 16, 1);
    RETURN;
END;

BEGIN TRAN;

UPDATE ps
SET scenario_kind = N'LegacyBase'
FROM pt.pricing_scenario ps
WHERE ps.scenario_kind = N'Base'
  AND ps.deleted_at IS NULL
  AND (
        ps.snapshot_contract_version IS NULL
        OR ps.captured_draft_revision IS NULL
      );

DECLARE @changed INT = @@ROWCOUNT;

SELECT @changed AS rows_reclassified, @DryRun AS dry_run;

IF @DryRun = 1
BEGIN
    ROLLBACK TRAN;
    SELECT N'Rolled back (dry run)' AS status;
END
ELSE
BEGIN
    COMMIT TRAN;
    SELECT N'Committed' AS status;
END;
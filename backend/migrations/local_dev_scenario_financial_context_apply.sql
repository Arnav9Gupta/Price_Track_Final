/*
  APPLY — freeze scenario COLA/GM context at capture (idempotent).
  Set @CONFIRM_APPLY = 1 after PREVIEW review.
*/
SET NOCOUNT ON;
IF DB_NAME() <> N'PriceTrack_Dev' RETURN;

DECLARE @CONFIRM_APPLY bit = 0;
IF @CONFIRM_APPLY <> 1
BEGIN
    SELECT N'Skipped — set @CONFIRM_APPLY = 1 to add scenario financial snapshot columns' AS status;
    RETURN;
END;

BEGIN TRY
    BEGIN TRAN;

    IF OBJECT_ID(N'pt.scenario_result', N'U') IS NULL
        THROW 50001, N'pt.scenario_result missing', 1;

    IF COL_LENGTH(N'pt.scenario_result', N'is_renewal_snapshot') IS NULL
        ALTER TABLE pt.scenario_result ADD is_renewal_snapshot BIT NULL;

    IF COL_LENGTH(N'pt.scenario_result', N'cola_fraction_snapshot') IS NULL
        ALTER TABLE pt.scenario_result ADD cola_fraction_snapshot DECIMAL(19, 6) NULL;

    IF COL_LENGTH(N'pt.scenario_result', N'project_vertical_snapshot') IS NULL
        ALTER TABLE pt.scenario_result ADD project_vertical_snapshot NVARCHAR(128) NULL;

    IF COL_LENGTH(N'pt.scenario_result', N'onshore_gm_ratio_snapshot') IS NULL
        ALTER TABLE pt.scenario_result ADD onshore_gm_ratio_snapshot DECIMAL(19, 6) NULL;

    IF COL_LENGTH(N'pt.scenario_result', N'offshore_gm_ratio_snapshot') IS NULL
        ALTER TABLE pt.scenario_result ADD offshore_gm_ratio_snapshot DECIMAL(19, 6) NULL;

    IF COL_LENGTH(N'pt.scenario_result', N'overall_gm_ratio_snapshot') IS NULL
        ALTER TABLE pt.scenario_result ADD overall_gm_ratio_snapshot DECIMAL(19, 6) NULL;

    COMMIT TRAN;
    SELECT N'Applied scenario financial snapshot columns' AS status;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRAN;
    THROW;
END CATCH;
-- APPLY — optional utilization columns on pt.pricing_case (PriceTrack_Dev only)
SET NOCOUNT ON;
DECLARE @CONFIRM_APPLY bit = 0;
IF @CONFIRM_APPLY = 0
BEGIN
    PRINT N'Set @CONFIRM_APPLY = 1 to apply utilization columns.';
    RETURN;
END;

BEGIN TRY
    BEGIN TRAN;
    IF OBJECT_ID(N'pt.pricing_case', N'U') IS NULL
        THROW 57001, N'pt.pricing_case missing', 1;

    IF COL_LENGTH(N'pt.pricing_case', N'prior_sow_weekly_hours') IS NULL
        EXEC(N'ALTER TABLE pt.pricing_case ADD prior_sow_weekly_hours decimal(18,4) NULL;');
    IF COL_LENGTH(N'pt.pricing_case', N'actual_weekly_hours') IS NULL
        EXEC(N'ALTER TABLE pt.pricing_case ADD actual_weekly_hours decimal(18,4) NULL;');
    IF COL_LENGTH(N'pt.pricing_case', N'contract_end_date') IS NULL
        EXEC(N'ALTER TABLE pt.pricing_case ADD contract_end_date date NULL;');

    COMMIT TRAN;
    PRINT N'Renewal utilization columns verified.';
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRAN;
    THROW;
END CATCH;
/*
  local_dev_master_selling_price_seed_apply.sql — STANDALONE APPLY (PriceTrack_Dev).
  Populates NULL price_per_hour from cost × multiplier; does not overwrite existing prices.
*/
SET NOCOUNT ON;
DECLARE @CONFIRM_APPLY bit = 0;

IF DB_NAME() <> N'PriceTrack_Dev' THROW 60000, N'PriceTrack_Dev only.', 1;
IF OBJECT_ID(N'pt.master_cost_rate', N'U') IS NULL THROW 60001, N'pt.master_cost_rate missing.', 1;
IF COL_LENGTH(N'pt.master_cost_rate', N'price_per_hour') IS NULL THROW 60002, N'Run local_dev_master_price_column_apply.sql first.', 1;
IF COL_LENGTH(N'pt.master_cost_rate', N'cost_per_hour') IS NULL THROW 60003, N'cost_per_hour missing.', 1;

SELECT @CONFIRM_APPLY AS confirm_apply_flag;
IF @CONFIRM_APPLY = 0
BEGIN
    SELECT N'No changes' AS transaction_status, 0 AS rows_updated;
    RETURN;
END;

DECLARE @master_rows bigint;
DECLARE @rows_with_price_before bigint;
DECLARE @rows_updated bigint = 0;
DECLARE @sql nvarchar(max);

SET @sql = N'SELECT @b = COUNT_BIG(*) FROM pt.master_cost_rate;';
EXEC sys.sp_executesql @sql, N'@b bigint OUTPUT', @b = @master_rows OUTPUT;

SET @sql = N'SELECT @b = SUM(CASE WHEN price_per_hour IS NOT NULL THEN 1 ELSE 0 END) FROM pt.master_cost_rate;';
EXEC sys.sp_executesql @sql, N'@b bigint OUTPUT', @b = @rows_with_price_before OUTPUT;

BEGIN TRY
    BEGIN TRANSACTION;

    SET @sql = N'
    UPDATE m
    SET price_per_hour = CASE
            WHEN m.delivery_side = N''Onshore'' THEN CAST(ROUND(m.cost_per_hour * CAST(1.95 AS DECIMAL(19,6)), 2) AS DECIMAL(19,6))
            ELSE CAST(ROUND(m.cost_per_hour * CAST(2.1 AS DECIMAL(19,6)), 2) AS DECIMAL(19,6))
        END,
        updated_at = SYSUTCDATETIME()
    FROM pt.master_cost_rate AS m
    WHERE m.cost_per_hour IS NOT NULL AND m.price_per_hour IS NULL;';
    EXEC sys.sp_executesql @sql;
    SET @rows_updated = @@ROWCOUNT;

    COMMIT TRANSACTION;

    SELECT
        N'Committed' AS transaction_status,
        @rows_updated AS rows_updated,
        @rows_with_price_before AS rows_with_price_before,
        @master_rows AS master_row_count_after;

    SET @sql = N'SELECT SUM(CASE WHEN price_per_hour IS NOT NULL THEN 1 ELSE 0 END) AS rows_with_price_after FROM pt.master_cost_rate;';
    EXEC sys.sp_executesql @sql;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;

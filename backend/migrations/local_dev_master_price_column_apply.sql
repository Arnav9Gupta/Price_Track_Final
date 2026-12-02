/*
  STANDALONE APPLY — add nullable price_per_hour to pt.master_cost_rate (idempotent).
  Does not modify existing cost_per_hour values or row count.
*/
SET NOCOUNT ON;
DECLARE @CONFIRM_APPLY bit = 0;

IF DB_NAME() <> N'PriceTrack_Dev' THROW 60000, N'PriceTrack_Dev only.', 1;
IF OBJECT_ID(N'pt.master_cost_rate', N'U') IS NULL THROW 60001, N'pt.master_cost_rate missing — run local_dev_admin_edit_schema.sql first.', 1;

SELECT @CONFIRM_APPLY AS confirm_apply_flag;
IF @CONFIRM_APPLY = 0
BEGIN
    SELECT N'No changes' AS transaction_status;
    RETURN;
END;

DECLARE @rows_before bigint;
DECLARE @rows_after bigint;
DECLARE @sql nvarchar(max);

SET @sql = N'SELECT @c = COUNT_BIG(*) FROM pt.master_cost_rate;';
EXEC sys.sp_executesql @sql, N'@c bigint OUTPUT', @c = @rows_before OUTPUT;

BEGIN TRY
    BEGIN TRANSACTION;

    IF COL_LENGTH(N'pt.master_cost_rate', N'price_per_hour') IS NULL
        ALTER TABLE pt.master_cost_rate ADD price_per_hour DECIMAL(19, 6) NULL;

    SET @sql = N'SELECT @c = COUNT_BIG(*) FROM pt.master_cost_rate;';
    EXEC sys.sp_executesql @sql, N'@c bigint OUTPUT', @c = @rows_after OUTPUT;

    IF @rows_before <> @rows_after
        THROW 60002, N'Row count changed during schema migration — rolled back.', 1;

    IF COL_LENGTH(N'pt.master_cost_rate', N'price_per_hour') IS NULL
        THROW 60003, N'price_per_hour column still missing after ALTER.', 1;

    COMMIT TRANSACTION;

    SELECT
        N'Committed' AS transaction_status,
        @rows_before AS master_rows_before,
        @rows_after AS master_rows_after,
        COL_LENGTH(N'pt.master_cost_rate', N'price_per_hour') AS price_per_hour_col_length;

    SELECT
        c.name AS column_name,
        ty.name AS type_name,
        c.precision,
        c.scale,
        c.is_nullable
    FROM sys.columns AS c
    INNER JOIN sys.types AS ty ON c.user_type_id = ty.user_type_id
    WHERE c.object_id = OBJECT_ID(N'pt.master_cost_rate', N'U')
      AND c.name = N'price_per_hour';
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
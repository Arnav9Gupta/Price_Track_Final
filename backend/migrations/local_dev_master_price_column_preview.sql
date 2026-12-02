/*
  READ-ONLY — pt.master_cost_rate price column readiness (PriceTrack_Dev).
  Safe before and after price_per_hour exists (no compile-time references to optional columns).
*/
SET NOCOUNT ON;

SELECT DB_NAME() AS current_database;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database — connect to PriceTrack_Dev' AS blocker, DB_NAME() AS current_database;
    RETURN;
END;

DECLARE @table_object_id int = OBJECT_ID(N'pt.master_cost_rate', N'U');
DECLARE @cost_col_length int = COL_LENGTH(N'pt.master_cost_rate', N'cost_per_hour');
DECLARE @price_col_length int = COL_LENGTH(N'pt.master_cost_rate', N'price_per_hour');

SELECT
    CASE WHEN @table_object_id IS NULL THEN 0 ELSE 1 END AS master_table_exists,
    @cost_col_length AS cost_per_hour_col_length,
    @price_col_length AS price_per_hour_col_length,
    CASE
        WHEN @table_object_id IS NULL THEN N'Blocked — table missing'
        WHEN @price_col_length IS NULL THEN N'Required — add price_per_hour DECIMAL(19,6) NULL'
        ELSE N'Not required — price_per_hour already present'
    END AS migration_status;

IF @table_object_id IS NULL
BEGIN
    SELECT N'pt.master_cost_rate missing — run local_dev_admin_edit_schema.sql first' AS blocker;
    RETURN;
END;

SELECT
    c.name AS column_name,
    ty.name AS type_name,
    c.max_length,
    c.precision,
    c.scale,
    c.is_nullable
FROM sys.columns AS c
INNER JOIN sys.types AS ty ON c.user_type_id = ty.user_type_id
WHERE c.object_id = @table_object_id
ORDER BY c.column_id;

SELECT
    N'price_per_hour' AS proposed_column_name,
    N'decimal' AS proposed_type_name,
    CAST(19 AS tinyint) AS proposed_precision,
    CAST(6 AS tinyint) AS proposed_scale,
    CAST(1 AS bit) AS proposed_nullable,
    N'Nullable selling price; no data backfill in schema migration' AS proposed_notes;

DECLARE @sql nvarchar(max);

SET @sql = N'SELECT COUNT_BIG(*) AS master_row_count FROM pt.master_cost_rate;';
EXEC sys.sp_executesql @sql;

IF @cost_col_length IS NOT NULL
BEGIN
    SET @sql = N'
SELECT
    COUNT_BIG(*) AS master_row_count,
    SUM(CASE WHEN m.cost_per_hour IS NOT NULL THEN 1 ELSE 0 END) AS rows_with_cost,
    SUM(CASE WHEN m.cost_per_hour IS NULL THEN 1 ELSE 0 END) AS rows_without_cost
FROM pt.master_cost_rate AS m;';
    EXEC sys.sp_executesql @sql;
END
ELSE
    SELECT N'cost_per_hour not found on pt.master_cost_rate — cannot profile cost population' AS cost_profile_blocker;

IF @price_col_length IS NOT NULL
BEGIN
    SET @sql = N'
SELECT
    SUM(CASE WHEN m.price_per_hour IS NOT NULL THEN 1 ELSE 0 END) AS rows_with_price,
    SUM(CASE WHEN m.price_per_hour IS NULL THEN 1 ELSE 0 END) AS rows_without_price
FROM pt.master_cost_rate AS m;';
    EXEC sys.sp_executesql @sql;
END
ELSE
    SELECT
        CAST(NULL AS bigint) AS rows_with_price,
        CAST(NULL AS bigint) AS rows_without_price,
        N'price_per_hour not present — rows_with_price not computed (run APPLY to add column)' AS note;
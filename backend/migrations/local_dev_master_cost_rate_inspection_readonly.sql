/*
  local_dev_master_cost_rate_inspection_readonly.sql
  READ-ONLY — schema and sample rows for pt.master_cost_rate (PriceTrack_Dev).
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

SELECT
    c.COLUMN_NAME,
    c.DATA_TYPE,
    c.CHARACTER_MAXIMUM_LENGTH,
    c.NUMERIC_PRECISION,
    c.NUMERIC_SCALE,
    c.IS_NULLABLE
FROM INFORMATION_SCHEMA.COLUMNS c
WHERE c.TABLE_SCHEMA = N'pt' AND c.TABLE_NAME = N'master_cost_rate'
ORDER BY c.ORDINAL_POSITION;

SELECT
    i.name AS index_name,
    i.is_unique,
    STRING_AGG(col.name, N', ') WITHIN GROUP (ORDER BY ic.key_ordinal) AS key_columns
FROM sys.indexes i
JOIN sys.index_columns ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
JOIN sys.columns col ON col.object_id = ic.object_id AND col.column_id = ic.column_id
WHERE i.object_id = OBJECT_ID(N'pt.master_cost_rate')
  AND i.is_primary_key = 0
GROUP BY i.name, i.is_unique
ORDER BY i.name;

SELECT TOP (25)
    delivery_side,
    category_snapshot,
    role_ref,
    experience_snapshot,
    cost_per_hour,
    price_per_hour
FROM pt.master_cost_rate
ORDER BY delivery_side, category_snapshot, role_ref, experience_snapshot;
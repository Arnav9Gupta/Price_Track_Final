/*
  READ-ONLY — pt.vertical_gm_ratio schema (PriceTrack_Dev).
*/
SET NOCOUNT ON;
IF DB_NAME() <> N'PriceTrack_Dev' BEGIN SELECT N'Wrong database' AS warning; RETURN; END;
SELECT CASE WHEN OBJECT_ID(N'pt.vertical_gm_ratio', N'U') IS NULL THEN 0 ELSE 1 END AS table_exists;
SELECT name, system_type_id, max_length, precision, scale
FROM sys.columns
WHERE object_id = OBJECT_ID(N'pt.vertical_gm_ratio')
ORDER BY column_id;
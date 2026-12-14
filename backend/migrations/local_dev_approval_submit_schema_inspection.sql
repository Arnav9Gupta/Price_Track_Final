/*
  local_dev_approval_submit_schema_inspection.sql
  READ-ONLY — PriceTrack_Dev approval submit NOT NULL / trigger verification.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

SELECT c.name AS column_name, c.is_nullable, t.name AS type_name, c.max_length
FROM sys.columns AS c
JOIN sys.types AS t ON t.user_type_id = c.user_type_id
WHERE c.object_id = OBJECT_ID(N'pt.approval_step')
ORDER BY c.column_id;

SELECT c.name AS column_name, c.is_nullable, t.name AS type_name
FROM sys.columns AS c
JOIN sys.types AS t ON t.user_type_id = c.user_type_id
WHERE c.object_id = OBJECT_ID(N'pt.version_financial_result')
ORDER BY c.column_id;

SELECT t.name AS trigger_name, OBJECT_NAME(t.parent_id) AS table_name, t.is_disabled
FROM sys.triggers AS t
WHERE t.name IN (
    N'TR_version_final_result_no_provisional',
    N'TR_approval_request_no_provisional',
    N'TR_version_status_guard'
)
ORDER BY t.name;

GO
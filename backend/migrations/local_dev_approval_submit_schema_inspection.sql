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

SELECT
    OBJECT_NAME(c.object_id) AS table_name,
    c.name AS column_name,
    c.is_nullable,
    CASE WHEN dc.object_id IS NOT NULL THEN 1 ELSE 0 END AS has_default,
    t.name AS type_name,
    c.max_length
FROM sys.columns AS c
JOIN sys.types AS t ON t.user_type_id = c.user_type_id
LEFT JOIN sys.default_constraints AS dc
    ON dc.parent_object_id = c.object_id AND dc.parent_column_id = c.column_id
WHERE c.object_id IN (
    OBJECT_ID(N'pt.approval_step'),
    OBJECT_ID(N'pt.approval_request'),
    OBJECT_ID(N'pt.version_financial_result'),
    OBJECT_ID(N'pt.notification_event'),
    OBJECT_ID(N'pt.notification_recipient'),
    OBJECT_ID(N'pt.case_event')
)
ORDER BY table_name, c.column_id;

SELECT
    OBJECT_NAME(c.object_id) AS table_name,
    c.name AS required_insert_column
FROM sys.columns AS c
LEFT JOIN sys.default_constraints AS dc
    ON dc.parent_object_id = c.object_id AND dc.parent_column_id = c.column_id
WHERE c.object_id IN (
    OBJECT_ID(N'pt.approval_step'),
    OBJECT_ID(N'pt.approval_request'),
    OBJECT_ID(N'pt.version_financial_result'),
    OBJECT_ID(N'pt.notification_event'),
    OBJECT_ID(N'pt.notification_recipient'),
    OBJECT_ID(N'pt.case_event')
)
  AND c.is_nullable = 0
  AND dc.object_id IS NULL
ORDER BY table_name, c.column_id;

SELECT t.name AS trigger_name, OBJECT_NAME(t.parent_id) AS table_name, t.is_disabled
FROM sys.triggers AS t
WHERE t.name IN (
    N'TR_version_final_result_no_provisional',
    N'TR_approval_request_no_provisional',
    N'TR_version_status_guard'
)
ORDER BY t.name;

GO
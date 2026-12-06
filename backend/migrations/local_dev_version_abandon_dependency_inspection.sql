/*
  local_dev_version_abandon_dependency_inspection.sql
  READ-ONLY — deployed-schema dependencies for provisional abandon / delete order.

  Run on PriceTrack_Dev before P3 apply and after contract deploy.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

SELECT N'=== P3 CONTRACT ===' AS section;

SELECT
    CASE WHEN OBJECT_ID(N'pt.fn_p3_abandon_contract_active', N'FN') IS NULL
         THEN CAST(0 AS bit)
         ELSE pt.fn_p3_abandon_contract_active() END AS contract_active;

SELECT name, OBJECT_NAME(parent_id) AS parent_table, is_disabled
FROM sys.triggers
WHERE name IN (N'TR_version_provisional_result_guard', N'TR_pricing_version_delete_guard')
ORDER BY name;

SELECT N'=== FOREIGN KEYS TO pt.pricing_version (delete order: children first) ===' AS section;

SELECT
    fk.name,
    OBJECT_NAME(fk.parent_object_id) AS child_table,
    c.name AS child_column,
    fk.delete_referential_action_desc
FROM sys.foreign_keys AS fk
INNER JOIN sys.foreign_key_columns AS fkc ON fkc.constraint_object_id = fk.object_id
INNER JOIN sys.columns AS c ON c.object_id = fk.parent_object_id AND c.column_id = fkc.parent_column_id
WHERE fk.referenced_object_id = OBJECT_ID(N'pt.pricing_version')
ORDER BY child_table, fk.name;

SELECT N'=== VERSION CHILD TABLES (existence) ===' AS section;

SELECT
    expected.name AS table_name,
    CASE WHEN OBJECT_ID(expected.name, N'U') IS NOT NULL THEN N'present' ELSE N'absent' END AS status
FROM (VALUES
    (N'pt.pricing_version'),
    (N'pt.version_provisional_result'),
    (N'pt.version_resource'),
    (N'pt.version_additional_cost'),
    (N'pt.version_cola'),
    (N'pt.version_financial_result'),
    (N'pt.approval_request'),
    (N'pt.approval_step'),
    (N'pt.notification_event')
) AS expected(name);

SELECT N'=== IMMUTABILITY TRIGGERS (resource/cost vs provisional_result) ===' AS section;

SELECT t.name, OBJECT_NAME(t.parent_id) AS table_name, t.is_disabled
FROM sys.triggers AS t
WHERE t.name IN (
    N'TR_version_resource_immutable',
    N'TR_version_cost_immutable',
    N'TR_version_provisional_result_guard',
    N'TR_pricing_version_delete_guard'
)
ORDER BY table_name, t.name;

SELECT N'=== DOCUMENTED ABANDON DELETE ORDER (application / sp) ===' AS section;

SELECT N'1 pt.version_cola (if present)' AS step
UNION ALL SELECT N'2 pt.version_provisional_result'
UNION ALL SELECT N'3 pt.version_resource'
UNION ALL SELECT N'4 pt.version_additional_cost'
UNION ALL SELECT N'5 pt.pricing_version';
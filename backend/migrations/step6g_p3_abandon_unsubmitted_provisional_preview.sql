/*
  step6g_p3_abandon_unsubmitted_provisional_preview.sql
  READ-ONLY — inspect P3 abandon contract prerequisites and Opportunity 07 eligibility.
  Target: PriceTrack_Dev only.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

DECLARE @CaseId uniqueidentifier = 'db782c22-9dfd-5746-9a6b-ef1ed00ef714';

SELECT N'=== CONTRACT FUNCTIONS ===' AS section;

SELECT
    N'fn_p3_abandon_contract_active' AS object_name,
    CASE WHEN OBJECT_ID(N'pt.fn_p3_abandon_contract_active', N'FN') IS NOT NULL
         THEN pt.fn_p3_abandon_contract_active()
         ELSE CAST(0 AS bit) END AS contract_active;

SELECT
    N'fn_provisional_snapshot_incomplete' AS object_name,
  CASE WHEN OBJECT_ID(N'pt.fn_provisional_snapshot_incomplete', N'FN') IS NOT NULL
         THEN N'deployed' ELSE N'missing' END AS status;

SELECT N'=== ORIGINAL / DEPLOYED TRIGGER DEFINITIONS ===' AS section;

SELECT N'TR_version_provisional_result_guard' AS trigger_name,
       OBJECT_DEFINITION(OBJECT_ID(N'pt.TR_version_provisional_result_guard')) AS definition;

SELECT N'TR_version_resource_immutable' AS trigger_name,
       OBJECT_DEFINITION(OBJECT_ID(N'pt.TR_version_resource_immutable')) AS definition;

SELECT N'TR_version_cost_immutable' AS trigger_name,
       OBJECT_DEFINITION(OBJECT_ID(N'pt.TR_version_cost_immutable')) AS definition;

SELECT N'TR_pricing_version_delete_guard' AS trigger_name,
       OBJECT_DEFINITION(OBJECT_ID(N'pt.TR_pricing_version_delete_guard')) AS definition;

SELECT N'TR_version_status_guard' AS trigger_name,
       OBJECT_DEFINITION(OBJECT_ID(N'pt.TR_version_status_guard')) AS definition;

SELECT N'=== FOREIGN KEYS REFERENCING pt.pricing_version ===' AS section;

SELECT
    fk.name AS fk_name,
    OBJECT_NAME(fk.parent_object_id) AS child_table,
    STRING_AGG(c_parent.name, N', ') WITHIN GROUP (ORDER BY fkc.constraint_column_id) AS child_columns,
    OBJECT_NAME(fk.referenced_object_id) AS parent_table
FROM sys.foreign_keys AS fk
INNER JOIN sys.foreign_key_columns AS fkc ON fkc.constraint_object_id = fk.object_id
INNER JOIN sys.columns AS c_parent ON c_parent.object_id = fk.parent_object_id AND c_parent.column_id = fkc.parent_column_id
WHERE fk.referenced_object_id = OBJECT_ID(N'pt.pricing_version')
GROUP BY fk.name, fk.parent_object_id, fk.referenced_object_id
ORDER BY child_table, fk_name;

SELECT N'=== UNIQUE INDEXES (pricing_version family) ===' AS section;

SELECT
    OBJECT_NAME(i.object_id) AS table_name,
    i.name AS index_name,
    i.has_filter,
    i.filter_definition,
    STRING_AGG(c.name, N', ') WITHIN GROUP (ORDER BY ic.key_ordinal) AS key_columns
FROM sys.indexes AS i
INNER JOIN sys.index_columns AS ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
INNER JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
WHERE i.object_id IN (
    OBJECT_ID(N'pt.pricing_version'),
    OBJECT_ID(N'pt.version_resource'),
    OBJECT_ID(N'pt.version_provisional_result'),
    OBJECT_ID(N'pt.version_financial_result'),
    OBJECT_ID(N'pt.approval_request')
)
  AND i.is_unique = 1
GROUP BY i.object_id, i.name, i.has_filter, i.filter_definition
ORDER BY table_name, index_name;

SELECT N'=== ALL VERSION-RELATED TRIGGERS ===' AS section;

SELECT
    t.name AS trigger_name,
    OBJECT_NAME(t.parent_id) AS table_name,
    t.is_disabled
FROM sys.triggers AS t
WHERE t.parent_id IN (
    OBJECT_ID(N'pt.pricing_version'),
    OBJECT_ID(N'pt.version_resource'),
    OBJECT_ID(N'pt.version_additional_cost'),
    OBJECT_ID(N'pt.version_provisional_result'),
    OBJECT_ID(N'pt.version_financial_result'),
    OBJECT_ID(N'pt.approval_request')
)
ORDER BY table_name, trigger_name;

SELECT N'=== OPPORTUNITY 07 BLOCKED PROVISIONAL ELIGIBILITY ===' AS section;

SELECT
    pc.proposal_number,
    pv.version_id,
    pv.version_number,
    pv.version_status,
    pv.submitted_at,
    pv.captured_draft_revision,
    vpr.financial_status,
    vpr.blockers_json,
    CASE
        WHEN pv.version_status <> N'Provisional' THEN N'not_provisional'
        WHEN pv.submitted_at IS NOT NULL THEN N'submitted'
        WHEN EXISTS (SELECT 1 FROM pt.approval_request ar WHERE ar.version_id = pv.version_id) THEN N'has_approval_request'
        WHEN EXISTS (SELECT 1 FROM pt.version_financial_result fr WHERE fr.version_id = pv.version_id) THEN N'has_financial_result'
        WHEN OBJECT_ID(N'pt.fn_provisional_snapshot_incomplete', N'FN') IS NOT NULL
         AND pt.fn_provisional_snapshot_incomplete(vpr.preview_json, vpr.blockers_json) = 0
            THEN N'snapshot_complete'
        ELSE N'abandon_eligible_incomplete'
    END AS p3_abandon_eligibility,
    CASE
        WHEN OBJECT_ID(N'pt.notification_event', N'U') IS NULL THEN N'notification_table_absent'
        WHEN EXISTS (SELECT 1 FROM pt.notification_event ne WHERE ne.version_id = pv.version_id)
            THEN N'has_notification_dependency'
        ELSE N'no_notification_dependency'
    END AS notification_dependency
FROM pt.pricing_case AS pc
LEFT JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id
LEFT JOIN pt.version_provisional_result AS vpr ON vpr.version_id = pv.version_id
WHERE pc.case_id = @CaseId
ORDER BY pv.version_number;

SELECT N'=== DOWNSTREAM DEPENDENCY CHECK (all versions on case) ===' AS section;

SELECT
    pv.version_id,
    pv.version_number,
    pv.version_status,
    (SELECT COUNT(*) FROM pt.approval_request ar WHERE ar.version_id = pv.version_id) AS approval_request_count,
    (SELECT COUNT(*) FROM pt.version_financial_result fr WHERE fr.version_id = pv.version_id) AS financial_result_count,
    CASE WHEN OBJECT_ID(N'pt.notification_event', N'U') IS NOT NULL
         THEN (SELECT COUNT(*) FROM pt.notification_event ne WHERE ne.version_id = pv.version_id)
         ELSE NULL END AS notification_event_count
FROM pt.pricing_version AS pv
WHERE pv.case_id = @CaseId
ORDER BY pv.version_number;
-- PREVIEW (read-only): submission trigger + immutable-inputs trigger + governance activation context.
SET NOCOUNT ON;

SELECT N'Database' AS check_name, DB_NAME() AS value;

SELECT N'TR_version_status_guard' AS check_name,
       CASE WHEN OBJECT_ID(N'pt.TR_version_status_guard', N'TR') IS NOT NULL THEN N'present' ELSE N'missing' END AS status;

SELECT N'TR_version_immutable_inputs' AS check_name,
       CASE WHEN OBJECT_ID(N'pt.TR_version_immutable_inputs', N'TR') IS NOT NULL THEN N'present' ELSE N'missing' END AS status;

SELECT N'TR restricts Provisional->Submitted only' AS check_name,
       CASE WHEN EXISTS (
           SELECT 1 FROM sys.triggers
           WHERE name = N'TR_version_status_guard'
             AND OBJECT_DEFINITION(object_id) LIKE N'%N''Submitted''%'
             AND OBJECT_DEFINITION(object_id) LIKE N'%PTSUBMIT%'
       ) THEN N'yes' ELSE N'no — run step6g_submission_workflow_apply.sql' END AS status;

SELECT N'PTSUBMIT context encoding (128-byte ASCII pad)' AS check_name,
       CONVERT(VARBINARY(128), CONVERT(VARCHAR(8), N'PTSUBMIT') + REPLICATE(CHAR(0), 120)) AS expected_context_info;

SELECT gv.version_number, gv.governance_version_id, gv.effective_from, gv.effective_to,
       (SELECT COUNT(*) FROM pt.governance_band gb WHERE gb.governance_version_id = gv.governance_version_id) AS band_count
FROM pt.governance_version AS gv
ORDER BY gv.version_number;

SELECT N'Active governance versions (backend query)' AS check_name,
       COUNT(*) AS active_count
FROM pt.governance_version AS gv
WHERE gv.effective_from <= SYSUTCDATETIME()
  AND (gv.effective_to IS NULL OR gv.effective_to > SYSUTCDATETIME())
  AND gv.version_number <> 9001;

SELECT N'Active governance with bands' AS check_name,
       COUNT(*) AS versions_with_bands
FROM pt.governance_version AS gv
WHERE gv.effective_from <= SYSUTCDATETIME()
  AND (gv.effective_to IS NULL OR gv.effective_to > SYSUTCDATETIME())
  AND gv.version_number <> 9001
  AND EXISTS (
      SELECT 1 FROM pt.governance_band gb WHERE gb.governance_version_id = gv.governance_version_id
  );

SELECT TOP (1) N'Recommended: apply step6g_governance_activation_apply.sql when active_count=0 or versions_with_bands=0' AS note
FROM pt.governance_version;
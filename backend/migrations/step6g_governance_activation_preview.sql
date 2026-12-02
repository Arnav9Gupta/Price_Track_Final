-- PREVIEW (read-only): governance activation, GM inclusivity columns, corrected bands (v9003).
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS check_name, DB_NAME() AS value;
    RETURN;
END;

SELECT N'gm_min_inclusive column' AS check_name,
       CASE WHEN COL_LENGTH(N'pt.governance_band', N'gm_min_inclusive') IS NOT NULL THEN N'present' ELSE N'missing — APPLY will add' END AS status;

SELECT N'gm_max_inclusive column' AS check_name,
       CASE WHEN COL_LENGTH(N'pt.governance_band', N'gm_max_inclusive') IS NOT NULL THEN N'present' ELSE N'missing — APPLY will add' END AS status;

SELECT N'governance_version column compatibility' AS check_name,
       CASE
           WHEN COL_LENGTH(N'pt.governance_version', N'configured_by') IS NULL
             OR COL_LENGTH(N'pt.governance_version', N'created_at') IS NULL
           THEN N'blocked — configured_by and created_at are required'
           WHEN COL_LENGTH(N'pt.governance_band_approver', N'band_approver_id') IS NULL
           THEN N'blocked — band_approver_id is required'
           ELSE N'ready'
       END AS status;

SELECT c.name AS governance_version_required_column
FROM sys.columns AS c
WHERE c.object_id = OBJECT_ID(N'pt.governance_version')
  AND c.is_nullable = 0
  AND c.is_identity = 0
  AND c.column_id > 1
  AND NOT EXISTS (
      SELECT 1 FROM sys.default_constraints AS d WHERE d.parent_object_id = c.object_id AND d.parent_column_id = c.column_id
  )
ORDER BY c.column_id;

SELECT N'Expected governance_version_id for version 9003' AS check_name,
       CAST(N'A3F29E70-8726-4000-9003-000000000003' AS uniqueidentifier) AS expected_id;

SELECT TOP (1)
       N'prior governance author' AS configured_by_source,
       gv.version_number, gv.configured_by, u.email, u.status
FROM pt.governance_version AS gv
LEFT JOIN dbo.auth_users AS u ON u.id = gv.configured_by
WHERE gv.version_number IN (9001, 9002)
ORDER BY gv.version_number DESC;

SELECT
       N'local admin — Asha Verma' AS configured_by_source,
       u.id, u.email, u.status
FROM dbo.auth_users AS u
INNER JOIN dbo.user_roles AS ur
    ON ur.user_id = u.id AND ur.is_active = 1 AND ur.role = N'admin'
WHERE u.status = N'active'
  AND LOWER(u.email) = N'asha.verma@example.com';

SELECT N'migration_ready — configured_by' AS check_name,
       CASE
           WHEN EXISTS (
               SELECT 1
               FROM pt.governance_version AS gv
               INNER JOIN dbo.auth_users AS u ON u.id = gv.configured_by
               WHERE gv.version_number IN (9001, 9002) AND u.status = N'active'
           ) THEN N'yes — will reuse prior governance configured_by'
           WHEN EXISTS (
               SELECT 1
               FROM dbo.auth_users AS u
               INNER JOIN dbo.user_roles AS ur
                   ON ur.user_id = u.id AND ur.is_active = 1 AND ur.role = N'admin'
               WHERE u.status = N'active' AND LOWER(u.email) = N'asha.verma@example.com'
           ) THEN N'yes — will use Asha Verma (admin)'
           WHEN (
               SELECT COUNT(DISTINCT u.id)
               FROM dbo.auth_users AS u
               INNER JOIN dbo.user_roles AS ur
                   ON ur.user_id = u.id AND ur.is_active = 1 AND ur.role = N'admin'
               WHERE u.status = N'active'
           ) = 1 THEN N'yes — will use sole active admin user'
           ELSE N'no — resolve admin configured_by before APPLY (see configured_by candidate queries)'
       END AS status;

SELECT gv.version_number, gv.governance_version_id, gv.effective_from, gv.effective_to,
       gv.configured_by,
       (SELECT COUNT(*) FROM pt.governance_band gb WHERE gb.governance_version_id = gv.governance_version_id) AS bands,
       (SELECT COUNT(*) FROM pt.governance_band_approver ga
        INNER JOIN pt.governance_band gb ON gb.band_id = ga.band_id
        WHERE gb.governance_version_id = gv.governance_version_id) AS approver_rows
FROM pt.governance_version AS gv
ORDER BY gv.version_number;

SELECT N'Backend effective_versions() row count' AS metric, COUNT(*) AS value
FROM pt.governance_version AS gv
WHERE gv.effective_from <= SYSUTCDATETIME()
  AND (gv.effective_to IS NULL OR gv.effective_to > SYSUTCDATETIME())
  AND gv.version_number <> 9001;

SELECT N'Active governance with bands' AS metric, COUNT(*) AS value
FROM pt.governance_version AS gv
WHERE gv.effective_from <= SYSUTCDATETIME()
  AND (gv.effective_to IS NULL OR gv.effective_to > SYSUTCDATETIME())
  AND gv.version_number <> 9001
  AND EXISTS (SELECT 1 FROM pt.governance_band gb WHERE gb.governance_version_id = gv.governance_version_id);

SELECT N'Corrected version 9003 already present' AS check_name,
       CASE WHEN EXISTS (SELECT 1 FROM pt.governance_version WHERE version_number = 9003) THEN N'yes' ELSE N'no' END AS status;

IF EXISTS (SELECT 1 FROM pt.governance_version WHERE version_number = 9003)
BEGIN
    IF EXISTS (
        SELECT 1 FROM pt.governance_version
        WHERE version_number = 9003
          AND governance_version_id <> CAST(N'A3F29E70-8726-4000-9003-000000000003' AS uniqueidentifier)
    )
        SELECT N'version 9003 id conflict' AS check_name, N'APPLY will fail — unexpected governance_version_id' AS status;

    DECLARE @bandPreviewSql nvarchar(max);
    IF COL_LENGTH(N'pt.governance_band', N'gm_min_inclusive') IS NOT NULL
        SET @bandPreviewSql = N'
            SELECT gb.priority, gb.revenue_min, gb.revenue_max, gb.min_inclusive, gb.max_inclusive,
                   gb.gm_min, gb.gm_max, gb.gm_min_inclusive, gb.gm_max_inclusive
            FROM pt.governance_band AS gb
            INNER JOIN pt.governance_version AS gv ON gv.governance_version_id = gb.governance_version_id
            WHERE gv.version_number = 9003
            ORDER BY gb.priority;';
    ELSE
        SET @bandPreviewSql = N'
            SELECT gb.priority, gb.revenue_min, gb.revenue_max, gb.min_inclusive, gb.max_inclusive,
                   gb.gm_min, gb.gm_max,
                   CAST(NULL AS bit) AS gm_min_inclusive,
                   CAST(NULL AS bit) AS gm_max_inclusive
            FROM pt.governance_band AS gb
            INNER JOIN pt.governance_version AS gv ON gv.governance_version_id = gb.governance_version_id
            WHERE gv.version_number = 9003
            ORDER BY gb.priority;';
    EXEC sys.sp_executesql @bandPreviewSql;

    SELECT ga.sequence_number, ga.approver_role_key, ga.approval_mode, gb.priority
    FROM pt.governance_band_approver AS ga
    INNER JOIN pt.governance_band AS gb ON gb.band_id = ga.band_id
    INNER JOIN pt.governance_version AS gv ON gv.governance_version_id = gb.governance_version_id
    WHERE gv.version_number = 9003
    ORDER BY gb.priority, ga.sequence_number;
END;

SELECT N'HISTORICAL: versions 9001/9002 rows' AS section,
       (SELECT COUNT(*) FROM pt.governance_band gb INNER JOIN pt.governance_version gv ON gv.governance_version_id = gb.governance_version_id WHERE gv.version_number IN (9001, 9002)) AS legacy_band_rows,
       (SELECT COUNT(*) FROM pt.approval_request) AS approval_request_rows;

SELECT N'backend approver role keys (expected)' AS check_name,
       N'sales_lead, bu_head, evp' AS expected_keys;
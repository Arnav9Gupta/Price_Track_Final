/*
  local_dev_admin_edit_inspection.sql — read-only (PriceTrack_Dev).
  Regional COLA uses authoritative pt.cola_rule (effective-dated), not a simplified master table.

  Run before local_dev_admin_edit_schema.sql (financial permissions / master_cost_rate only).
  Optional seed: local_dev_admin_master_cola_seed.sql (diagnostics only — no inserts).
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
END;

PRINT N'=== Financial permission keys (pricing cost visibility) ===';
SELECT permission_key, area, label, is_sensitive, kind
FROM dbo.access_permission
WHERE permission_key LIKE N'pricing:%'
   OR area = N'pricing'
ORDER BY permission_key;

PRINT N'=== financial_view supplemental role ===';
SELECT role_key, is_active FROM dbo.access_role WHERE role_key IN (N'financial_view', N'admin');
SELECT role_key, permission_key
FROM dbo.access_role_permission
WHERE permission_key LIKE N'pricing:%financial%'
   OR permission_key LIKE N'pricing:%cost%';

PRINT N'=== Per-user financial_view grants (dbo.user_roles) ===';
SELECT u.email, ur.role, ur.is_active
FROM dbo.auth_users AS u
JOIN dbo.user_roles AS ur ON ur.user_id = u.id
WHERE ur.role = N'financial_view'
ORDER BY u.email;

PRINT N'=== Assignment roles per case ===';
SELECT
    pc.case_display_id,
    ca.assignment_role,
    u.display_name
FROM pt.pricing_case AS pc
LEFT JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id
LEFT JOIN dbo.auth_users AS u ON u.id = ca.user_id
ORDER BY pc.case_display_id, ca.assignment_role;

PRINT N'=== pt.master_cost_rate / cola_rule / version_cola catalog ===';
SELECT t.name AS table_name
FROM sys.tables AS t
WHERE t.schema_id = SCHEMA_ID(N'pt')
  AND t.name IN (
      N'master_cost_rate', N'cola_rule', N'version_cola',
      N'pricing_master_rate', N'standard_rate', N'regional_cola'
  )
ORDER BY t.name;

IF OBJECT_ID(N'pt.master_cost_rate', N'U') IS NOT NULL
BEGIN
    SELECT delivery_side, COUNT(*) AS row_count
    FROM pt.master_cost_rate
    GROUP BY delivery_side;
END;

IF OBJECT_ID(N'pt.cola_rule', N'U') IS NOT NULL
BEGIN
    PRINT N'=== pt.cola_rule columns (schema contract) ===';
    SELECT c.name, t.name AS type_name, c.is_nullable
    FROM sys.columns AS c
    JOIN sys.types AS t ON t.user_type_id = c.user_type_id
    JOIN sys.tables AS tab ON tab.object_id = c.object_id
    WHERE tab.schema_id = SCHEMA_ID(N'pt') AND tab.name = N'cola_rule'
    ORDER BY c.column_id;

    PRINT N'=== All COLA rules (history) ===';
    SELECT
        cr.cola_rule_id,
        cr.region_ref,
        cr.rule_version,
        cr.cola_pct,
        cr.effective_from,
        cr.effective_to,
        cr.configured_by,
        u.email AS configured_by_email,
        cr.created_at
    FROM pt.cola_rule AS cr
    LEFT JOIN dbo.auth_users AS u ON u.id = cr.configured_by
    ORDER BY cr.region_ref, cr.rule_version, cr.effective_from;

    PRINT N'=== Active COLA rules as of now (UTC) ===';
    ;WITH AS_OF AS (SELECT SYSUTCDATETIME() AS ts)
    SELECT
        cr.region_ref,
        cr.rule_version,
        cr.cola_pct,
        cr.effective_from,
        cr.effective_to,
        cr.cola_rule_id,
        cr.configured_by
    FROM pt.cola_rule AS cr
    CROSS JOIN AS_OF AS a
    WHERE cr.effective_from <= a.ts
      AND (cr.effective_to IS NULL OR cr.effective_to > a.ts)
    ORDER BY cr.region_ref, cr.rule_version DESC;

    PRINT N'=== Expired COLA rules ===';
    ;WITH AS_OF AS (SELECT SYSUTCDATETIME() AS ts)
    SELECT cr.region_ref, cr.rule_version, cr.cola_pct, cr.effective_from, cr.effective_to
    FROM pt.cola_rule AS cr
    CROSS JOIN AS_OF AS a
    WHERE cr.effective_to IS NOT NULL AND cr.effective_to <= a.ts
    ORDER BY cr.region_ref, cr.effective_to DESC;

    PRINT N'=== Regions and distinct rule versions ===';
    SELECT
        region_ref,
        COUNT(*) AS rule_rows,
        MIN(rule_version) AS min_version,
        MAX(rule_version) AS max_version
    FROM pt.cola_rule
    GROUP BY region_ref
    ORDER BY region_ref;

    PRINT N'=== Overlapping effective periods (active overlap) ===';
    ;WITH AS_OF AS (SELECT SYSUTCDATETIME() AS ts),
    active AS (
        SELECT cr.region_ref, cr.cola_rule_id, cr.rule_version, cr.effective_from, cr.effective_to
        FROM pt.cola_rule AS cr
        CROSS JOIN AS_OF AS a
        WHERE cr.effective_from <= a.ts
          AND (cr.effective_to IS NULL OR cr.effective_to > a.ts)
    )
    SELECT
        a1.region_ref,
        a1.cola_rule_id AS rule_a,
        a1.rule_version AS version_a,
        a2.cola_rule_id AS rule_b,
        a2.rule_version AS version_b
    FROM active AS a1
    JOIN active AS a2
        ON a1.region_ref = a2.region_ref
       AND a1.cola_rule_id < a2.cola_rule_id;
END;

IF OBJECT_ID(N'pt.version_cola', N'U') IS NOT NULL
BEGIN
    PRINT N'=== Recent version_cola snapshots (pricing versions) ===';
    SELECT TOP (20)
        vc.version_cola_id,
        vc.version_id,
        vc.region_snapshot,
        vc.cola_pct,
        vc.rule_effective_from,
        vc.cola_rule_id,
        vc.renewal_source_ref
    FROM pt.version_cola AS vc
    ORDER BY vc.rule_effective_from DESC, vc.version_cola_id DESC;
END;

PRINT N'=== Admin audit tables ===';
SELECT name FROM sys.tables WHERE name IN (N'access_audit', N'case_event') ORDER BY name;
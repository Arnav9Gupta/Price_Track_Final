/*
  local_dev_admin_master_cola_seed.sql — read-only diagnostics (PriceTrack_Dev).

  Does NOT create, alter, insert, update, or delete any data or schema.

  Run after local_dev_admin_edit_inspection.sql and schema migration (if applied).
  COLA master edits belong in Live Administration — not in this script.

  Storage convention: pt.cola_rule.cola_pct is a unit fraction (0.030000 = 3% display).
  Active rule: effective_from <= SYSUTCDATETIME() AND (effective_to IS NULL OR effective_to > SYSUTCDATETIME())
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

IF OBJECT_ID(N'pt.cola_rule', N'U') IS NULL
BEGIN
    SELECT N'pt.cola_rule missing' AS blocker;
    RETURN;
END;

PRINT N'=== Schema columns on pt.cola_rule ===';
SELECT c.name, t.name AS type_name, c.is_nullable
FROM sys.columns AS c
JOIN sys.types AS t ON t.user_type_id = c.user_type_id
JOIN sys.tables AS tab ON tab.object_id = c.object_id
WHERE tab.schema_id = SCHEMA_ID(N'pt') AND tab.name = N'cola_rule'
ORDER BY c.column_id;

PRINT N'=== Eligible Admin users (configured_by candidates) ===';
SELECT TOP (20)
    u.id,
    u.email,
    u.display_name,
    u.status
FROM dbo.auth_users AS u
WHERE u.status = N'active'
  AND (
      u.email LIKE N'%admin%'
      OR u.email LIKE N'asha.verma%'
      OR EXISTS (
          SELECT 1
          FROM dbo.user_roles AS ur
          INNER JOIN dbo.access_role AS ar
              ON ar.role_key = ur.role AND ar.is_active = 1
          WHERE ur.user_id = u.id
            AND ur.is_active = 1
            AND ur.role = N'admin'
      )
  )
ORDER BY u.email;

PRINT N'=== All COLA rules (history) ===';
SELECT
    cr.cola_rule_id,
    cr.region_ref,
    cr.rule_version,
    cr.cola_pct,
    CASE
        WHEN cr.cola_pct IS NULL THEN NULL
        WHEN cr.cola_pct > 1 THEN cr.cola_pct
        ELSE cr.cola_pct * 100
    END AS cola_pct_display,
    cr.effective_from,
    cr.effective_to,
    cr.configured_by,
    u.email AS configured_by_email,
    cr.created_at
FROM pt.cola_rule AS cr
LEFT JOIN dbo.auth_users AS u ON u.id = cr.configured_by
ORDER BY cr.region_ref, cr.rule_version, cr.effective_from;

PRINT N'=== Active COLA rules (effective-date convention, UTC now) ===';
;WITH AS_OF AS (SELECT SYSUTCDATETIME() AS ts)
SELECT
    cr.region_ref,
    cr.rule_version,
    cr.cola_pct,
    CASE
        WHEN cr.cola_pct > 1 THEN cr.cola_pct
        ELSE cr.cola_pct * 100
    END AS cola_pct_display,
    cr.effective_from,
    cr.effective_to,
    cr.cola_rule_id,
    cr.configured_by
FROM pt.cola_rule AS cr
CROSS JOIN AS_OF AS a
WHERE cr.effective_from <= a.ts
  AND (cr.effective_to IS NULL OR cr.effective_to > a.ts)
ORDER BY cr.region_ref, cr.rule_version DESC;

PRINT N'=== Regions and rule-version summary ===';
SELECT
    region_ref,
    COUNT(*) AS rule_rows,
    MIN(rule_version) AS min_rule_version,
    MAX(rule_version) AS max_rule_version,
    MAX(created_at) AS last_created_at
FROM pt.cola_rule
GROUP BY region_ref
ORDER BY region_ref;

PRINT N'=== Development region grid: missing active rule ===';
;WITH AS_OF AS (SELECT SYSUTCDATETIME() AS ts),
refs(region_ref) AS (
    SELECT N'APAC'
    UNION ALL SELECT N'India'
    UNION ALL SELECT N'US'
    UNION ALL SELECT N'LatAm'
    UNION ALL SELECT N'Europe'
    UNION ALL SELECT N'North America'
)
SELECT
    r.region_ref,
    N'No active cola_rule row at SYSUTCDATETIME()' AS note
FROM refs AS r
WHERE NOT EXISTS (
    SELECT 1
    FROM pt.cola_rule AS cr
    CROSS JOIN AS_OF AS a
    WHERE cr.region_ref = r.region_ref
      AND cr.effective_from <= a.ts
      AND (cr.effective_to IS NULL OR cr.effective_to > a.ts)
);

PRINT N'=== Overlapping active effective periods (should return zero rows) ===';
;WITH AS_OF AS (SELECT SYSUTCDATETIME() AS ts),
active AS (
    SELECT
        cr.region_ref,
        cr.cola_rule_id,
        cr.rule_version,
        cr.effective_from,
        cr.effective_to,
        cr.cola_pct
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
INNER JOIN active AS a2
    ON a1.region_ref = a2.region_ref
   AND a1.cola_rule_id < a2.cola_rule_id;

PRINT N'=== version_cola snapshots (read-only — do not modify) ===';
IF OBJECT_ID(N'pt.version_cola', N'U') IS NOT NULL
BEGIN
    SELECT COUNT(*) AS version_cola_row_count FROM pt.version_cola;

    SELECT TOP (10)
        vc.version_cola_id,
        vc.version_id,
        vc.region_snapshot,
        vc.cola_pct,
        CASE
            WHEN vc.cola_pct IS NULL THEN NULL
            WHEN vc.cola_pct > 1 THEN vc.cola_pct
            ELSE vc.cola_pct * 100
        END AS cola_pct_display,
        vc.rule_effective_from,
        vc.cola_rule_id,
        vc.renewal_source_ref
    FROM pt.version_cola AS vc
    ORDER BY vc.rule_effective_from DESC, vc.version_cola_id DESC;
END
ELSE
    SELECT N'pt.version_cola not present' AS version_cola_status;

SELECT N'Diagnostics complete — no DML executed' AS status;
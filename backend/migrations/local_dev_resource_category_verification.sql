/*
  local_dev_resource_category_verification.sql — SCRIPT 2 of 2 (PriceTrack_Dev only)

  Read-only verification and Live Mode dropdown inspection.
  Run AFTER local_dev_resource_category_schema.sql in SSMS 22.

  Does not INSERT, UPDATE, or DELETE data.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS status, DB_NAME() AS current_database;
    RETURN;
END;

/* ----- Batch A: column guard ----- */
SELECT
    t.name AS table_name,
    CASE WHEN COL_LENGTH(N'pt.' + t.name, N'category_snapshot') IS NULL THEN N'missing' ELSE N'present' END AS category_snapshot_column
FROM (VALUES (N'draft_resource'), (N'scenario_resource'), (N'version_resource')) AS x(n)
INNER JOIN sys.tables AS t ON t.name = x.n AND t.schema_id = SCHEMA_ID(N'pt')
ORDER BY t.name;

IF EXISTS (
    SELECT 1
    FROM (VALUES (N'draft_resource'), (N'scenario_resource'), (N'version_resource')) AS x(n)
    INNER JOIN sys.tables AS t ON t.name = x.n AND t.schema_id = SCHEMA_ID(N'pt')
    WHERE COL_LENGTH(N'pt.' + t.name, N'category_snapshot') IS NULL
)
BEGIN
    SELECT
        N'ABORT' AS verification_status,
        N'Run local_dev_resource_category_schema.sql first — category_snapshot is not present on all tables.' AS detail;
    RETURN;
END;

GO

/* ----- Batch B: category population (draft rows only) ----- */
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    RETURN;

PRINT N'=== pt.draft_resource — category_snapshot coverage ===';
SELECT
    COUNT_BIG(*) AS draft_resource_rows,
    SUM(CASE WHEN category_snapshot IS NULL OR LTRIM(RTRIM(category_snapshot)) = N'' THEN 1 ELSE 0 END) AS category_null_or_blank,
    SUM(CASE WHEN category_snapshot IS NOT NULL AND LTRIM(RTRIM(category_snapshot)) <> N'' THEN 1 ELSE 0 END) AS category_populated
FROM pt.draft_resource;

PRINT N'=== pt.draft_resource — value distribution (role, experience, category) ===';
SELECT
    category_snapshot,
    role_ref,
    REPLACE(LTRIM(RTRIM(experience_snapshot)), NCHAR(8211), N'-') AS experience_normalized,
    COUNT_BIG(*) AS row_count
FROM pt.draft_resource
GROUP BY
    category_snapshot,
    role_ref,
    REPLACE(LTRIM(RTRIM(experience_snapshot)), NCHAR(8211), N'-'),
    delivery_side
ORDER BY row_count DESC, delivery_side, category_snapshot, role_ref;

GO

/* ----- Batch C: rows outside Live dropdown roster (report only) ----- */
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    RETURN;

PRINT N'=== Working draft rows outside Live dropdown roster (no auto-fix) ===';

SELECT
    r.draft_resource_id,
    r.delivery_side,
    r.category_snapshot,
    r.role_ref,
    REPLACE(LTRIM(RTRIM(r.experience_snapshot)), NCHAR(8211), N'-') AS experience_normalized,
    CASE
        WHEN r.category_snapshot IS NOT NULL
             AND LTRIM(RTRIM(r.category_snapshot)) <> N''
             AND LTRIM(RTRIM(r.category_snapshot)) NOT IN (N'Analytics', N'Data Engineering', N'BI', N'AIML')
            THEN N'category_outside_roster'
        WHEN r.role_ref IS NOT NULL
             AND LTRIM(RTRIM(r.role_ref)) NOT IN (N'Analyst', N'Senior Analyst', N'Lead Analyst')
            THEN N'role_outside_roster'
        WHEN r.experience_snapshot IS NOT NULL
             AND LTRIM(RTRIM(r.experience_snapshot)) <> N''
             AND REPLACE(LTRIM(RTRIM(r.experience_snapshot)), NCHAR(8211), N'-') NOT IN (
                 N'0-2 yrs', N'3-5 yrs', N'6-9 yrs', N'10+ yrs'
             )
            THEN N'experience_outside_roster'
        ELSE N'other'
    END AS roster_mismatch_reason
FROM pt.draft_resource AS r
WHERE (r.category_snapshot IS NOT NULL AND LTRIM(RTRIM(r.category_snapshot)) <> N''
       AND LTRIM(RTRIM(r.category_snapshot)) NOT IN (N'Analytics', N'Data Engineering', N'BI', N'AIML'))
   OR (r.role_ref IS NOT NULL AND LTRIM(RTRIM(r.role_ref)) NOT IN (N'Analyst', N'Senior Analyst', N'Lead Analyst'))
   OR (
        r.experience_snapshot IS NOT NULL
        AND LTRIM(RTRIM(r.experience_snapshot)) <> N''
        AND REPLACE(LTRIM(RTRIM(r.experience_snapshot)), NCHAR(8211), N'-') NOT IN (
            N'0-2 yrs', N'3-5 yrs', N'6-9 yrs', N'10+ yrs'
        )
      )
ORDER BY r.delivery_side, r.draft_resource_id;

SELECT
    SUM(CASE WHEN roster_mismatch_reason = N'category_outside_roster' THEN 1 ELSE 0 END) AS category_outside_roster,
    SUM(CASE WHEN roster_mismatch_reason = N'role_outside_roster' THEN 1 ELSE 0 END) AS role_outside_roster,
    SUM(CASE WHEN roster_mismatch_reason = N'experience_outside_roster' THEN 1 ELSE 0 END) AS experience_outside_roster
FROM (
    SELECT
        CASE
            WHEN r.category_snapshot IS NOT NULL
                 AND LTRIM(RTRIM(r.category_snapshot)) <> N''
                 AND LTRIM(RTRIM(r.category_snapshot)) NOT IN (N'Analytics', N'Data Engineering', N'BI', N'AIML')
                THEN N'category_outside_roster'
            WHEN r.role_ref IS NOT NULL
                 AND LTRIM(RTRIM(r.role_ref)) NOT IN (N'Analyst', N'Senior Analyst', N'Lead Analyst')
                THEN N'role_outside_roster'
            WHEN r.experience_snapshot IS NOT NULL
                 AND LTRIM(RTRIM(r.experience_snapshot)) <> N''
                 AND REPLACE(LTRIM(RTRIM(r.experience_snapshot)), NCHAR(8211), N'-') NOT IN (
                     N'0-2 yrs', N'3-5 yrs', N'6-9 yrs', N'10+ yrs'
                 )
                THEN N'experience_outside_roster'
            ELSE NULL
        END AS roster_mismatch_reason
    FROM pt.draft_resource AS r
    WHERE (r.category_snapshot IS NOT NULL AND LTRIM(RTRIM(r.category_snapshot)) <> N''
           AND LTRIM(RTRIM(r.category_snapshot)) NOT IN (N'Analytics', N'Data Engineering', N'BI', N'AIML'))
       OR (r.role_ref IS NOT NULL AND LTRIM(RTRIM(r.role_ref)) NOT IN (N'Analyst', N'Senior Analyst', N'Lead Analyst'))
       OR (
            r.experience_snapshot IS NOT NULL
            AND LTRIM(RTRIM(r.experience_snapshot)) <> N''
            AND REPLACE(LTRIM(RTRIM(r.experience_snapshot)), NCHAR(8211), N'-') NOT IN (
                N'0-2 yrs', N'3-5 yrs', N'6-9 yrs', N'10+ yrs'
            )
          )
) AS x;

GO

/* ----- Batch D: scenario / version snapshot tables (read-only counts) ----- */
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    RETURN;

IF OBJECT_ID(N'pt.scenario_resource', N'U') IS NOT NULL
BEGIN
    PRINT N'=== pt.scenario_resource — category_snapshot coverage ===';
    SELECT
        COUNT_BIG(*) AS scenario_resource_rows,
        SUM(CASE WHEN category_snapshot IS NULL OR LTRIM(RTRIM(category_snapshot)) = N'' THEN 1 ELSE 0 END) AS category_null_or_blank,
        SUM(CASE WHEN category_snapshot IS NOT NULL AND LTRIM(RTRIM(category_snapshot)) <> N'' THEN 1 ELSE 0 END) AS category_populated
    FROM pt.scenario_resource;
END;

IF OBJECT_ID(N'pt.version_resource', N'U') IS NOT NULL
BEGIN
    PRINT N'=== pt.version_resource — category_snapshot coverage ===';
    SELECT
        COUNT_BIG(*) AS version_resource_rows,
        SUM(CASE WHEN category_snapshot IS NULL OR LTRIM(RTRIM(category_snapshot)) = N'' THEN 1 ELSE 0 END) AS category_null_or_blank,
        SUM(CASE WHEN category_snapshot IS NOT NULL AND LTRIM(RTRIM(category_snapshot)) <> N'' THEN 1 ELSE 0 END) AS category_populated
    FROM pt.version_resource;
END;

SELECT N'Verification complete. Restart FastAPI and save a Working Draft row in Live Mode to persist category_snapshot.' AS next_step;

GO
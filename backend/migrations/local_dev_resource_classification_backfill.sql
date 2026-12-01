/*
  local_dev_resource_classification_backfill.sql
  DATA FIX — PriceTrack_Dev only (synthetic Working Draft resources).

  Maps legacy fictional classifications to the Live estimation roster:
    Fictional Data Science        → category AIML
    Fictional Data Engineering    → category Data Engineering
    Invalid / fictional role_ref  → Analyst | Senior Analyst | Lead Analyst (deterministic)

  Synthetic seed convention (see frontend/src/live/liveMappers.selfcheck.ts):
    Onshore  rows: role_ref "Fictional Data Science"     (category often empty)
    Offshore rows: role_ref "Fictional Data Engineering" (category often empty)
  Category resolution MUST evaluate role_ref and delivery_side before treating
  empty category_snapshot as AIML (see ResolveCategorySnapshot inline function below).

  DOES NOT UPDATE pt.scenario_resource or pt.version_resource.
  ONLY updates pt.draft_resource where working_draft.draft_status = N'Editable'.

  Review PREVIEW result sets before running the UPDATE batch.
  If Offshore rows were already mis-set to AIML, use:
    local_dev_resource_category_correction.sql (preview)
    local_dev_resource_category_correction_apply.sql

  Cursor does not execute this script.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

IF OBJECT_ID(N'pt.draft_resource', N'U') IS NULL
   OR OBJECT_ID(N'pt.working_draft', N'U') IS NULL
BEGIN
    THROW 59810, N'Expected pt.working_draft and pt.draft_resource', 1;
END;

DECLARE @LiveCategories TABLE (category_name nvarchar(128) NOT NULL PRIMARY KEY);
INSERT INTO @LiveCategories (category_name)
VALUES (N'Analytics'), (N'Data Engineering'), (N'BI'), (N'AIML');

DECLARE @LiveRoles TABLE (role_index tinyint NOT NULL PRIMARY KEY, role_name nvarchar(128) NOT NULL);
INSERT INTO @LiveRoles (role_index, role_name)
VALUES (0, N'Analyst'), (1, N'Senior Analyst'), (2, N'Lead Analyst');

/* ----- PREVIEW: rows eligible for classification repair ----- */
PRINT N'=== PREVIEW — eligible draft_resource rows (Editable working drafts) ===';

;WITH eligible AS (
    SELECT
        pc.case_id,
        wd.draft_id,
        wd.draft_status,
        r.draft_resource_id,
        r.delivery_side,
        r.category_snapshot,
        r.role_ref,
        r.experience_snapshot,
        r.effective_cost_rate,
        r.effective_price_rate,
        CASE
            WHEN LTRIM(RTRIM(LOWER(ISNULL(r.category_snapshot, N'')))) IN (
                N'fictional data science', N'fictional data engineering'
            )
                OR (
                    LTRIM(RTRIM(ISNULL(r.category_snapshot, N''))) <> N''
                    AND r.category_snapshot NOT IN (SELECT category_name FROM @LiveCategories)
                )
                OR LTRIM(RTRIM(ISNULL(r.category_snapshot, N''))) = N''
            THEN 1
            ELSE 0
        END AS needs_category,
        CASE
            WHEN r.role_ref IS NULL
                OR LTRIM(RTRIM(r.role_ref)) = N''
                OR r.role_ref NOT IN (SELECT role_name FROM @LiveRoles)
            THEN 1
            ELSE 0
        END AS needs_role
    FROM pt.pricing_case AS pc
    INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    INNER JOIN pt.draft_resource AS r ON r.draft_id = wd.draft_id
    WHERE wd.draft_status = N'Editable'
)
SELECT *
FROM eligible
WHERE needs_category = 1 OR needs_role = 1
ORDER BY case_id, delivery_side, draft_resource_id;

PRINT N'=== PREVIEW — proposed category and role (no DML) ===';

;WITH eligible AS (
    SELECT
        pc.case_id,
        r.draft_resource_id,
        r.delivery_side,
        r.category_snapshot AS category_before,
        r.role_ref AS role_before,
        r.experience_snapshot,
        CASE
            WHEN LTRIM(RTRIM(ISNULL(r.category_snapshot, N''))) <> N''
                AND r.category_snapshot IN (SELECT category_name FROM @LiveCategories)
            THEN r.category_snapshot
            WHEN LTRIM(RTRIM(LOWER(ISNULL(r.role_ref, N'')))) LIKE N'fictional data engineering%'
                OR LTRIM(RTRIM(LOWER(ISNULL(r.category_snapshot, N'')))) = N'fictional data engineering'
            THEN N'Data Engineering'
            WHEN LTRIM(RTRIM(LOWER(ISNULL(r.role_ref, N'')))) LIKE N'fictional data science%'
                OR LTRIM(RTRIM(LOWER(ISNULL(r.category_snapshot, N'')))) = N'fictional data science'
            THEN N'AIML'
            WHEN LTRIM(RTRIM(ISNULL(r.category_snapshot, N''))) = N''
                OR r.category_snapshot IS NULL
            THEN
                CASE
                    WHEN LOWER(LTRIM(RTRIM(r.delivery_side))) = N'offshore' THEN N'Data Engineering'
                    ELSE N'AIML'
                END
            ELSE NULL
        END AS category_proposed,
        lr.role_name AS role_proposed
    FROM pt.pricing_case AS pc
    INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    INNER JOIN pt.draft_resource AS r ON r.draft_id = wd.draft_id
    INNER JOIN @LiveRoles AS lr
        ON lr.role_index = ABS(CHECKSUM(r.draft_resource_id)) % 3
    WHERE wd.draft_status = N'Editable'
)
SELECT
    e.*,
    CASE
        WHEN category_proposed IS NULL THEN N'UNRESOLVED — manual review'
        ELSE N'OK'
    END AS category_status
FROM eligible AS e
WHERE
    category_proposed IS NOT NULL
       AND (
           category_before IS NULL
           OR LTRIM(RTRIM(category_before)) = N''
           OR category_before NOT IN (SELECT category_name FROM @LiveCategories)
           OR LOWER(LTRIM(RTRIM(category_before))) LIKE N'fictional%'
       )
    OR role_before IS NULL
    OR LTRIM(RTRIM(role_before)) = N''
    OR role_before NOT IN (SELECT role_name FROM @LiveRoles)
ORDER BY case_id, draft_resource_id;

PRINT N'=== PREVIEW — rows on non-Editable drafts (excluded from update) ===';
SELECT
    pc.case_id,
    wd.draft_status,
    COUNT_BIG(*) AS resource_rows
FROM pt.pricing_case AS pc
INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
INNER JOIN pt.draft_resource AS r ON r.draft_id = wd.draft_id
WHERE wd.draft_status <> N'Editable'
GROUP BY pc.case_id, wd.draft_status
ORDER BY pc.case_id;

GO

/* ----- UPDATE (single transaction) ----- */
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    THROW 59811, N'This script must run on database PriceTrack_Dev only.', 1;
END;

BEGIN TRY
    BEGIN TRANSACTION;

    DECLARE @LiveCategories TABLE (category_name nvarchar(128) NOT NULL PRIMARY KEY);
    INSERT INTO @LiveCategories (category_name)
    VALUES (N'Analytics'), (N'Data Engineering'), (N'BI'), (N'AIML');

    DECLARE @LiveRoles TABLE (role_index tinyint NOT NULL PRIMARY KEY, role_name nvarchar(128) NOT NULL);
    INSERT INTO @LiveRoles (role_index, role_name)
    VALUES (0, N'Analyst'), (1, N'Senior Analyst'), (2, N'Lead Analyst');

  IF COL_LENGTH(N'pt.draft_resource', N'category_snapshot') IS NULL
      OR COL_LENGTH(N'pt.draft_resource', N'role_ref') IS NULL
  BEGIN
      THROW 59812, N'Missing pt.draft_resource.category_snapshot or role_ref', 1;
  END;

    UPDATE r
    SET
        /* Same order as PREVIEW — never map empty category to AIML before role/side checks */
        category_snapshot = CASE
            WHEN LTRIM(RTRIM(ISNULL(r.category_snapshot, N''))) <> N''
                AND r.category_snapshot IN (SELECT category_name FROM @LiveCategories)
            THEN r.category_snapshot
            WHEN LTRIM(RTRIM(LOWER(ISNULL(r.role_ref, N'')))) LIKE N'fictional data engineering%'
                OR LTRIM(RTRIM(LOWER(ISNULL(r.category_snapshot, N'')))) = N'fictional data engineering'
            THEN N'Data Engineering'
            WHEN LTRIM(RTRIM(LOWER(ISNULL(r.role_ref, N'')))) LIKE N'fictional data science%'
                OR LTRIM(RTRIM(LOWER(ISNULL(r.category_snapshot, N'')))) = N'fictional data science'
            THEN N'AIML'
            WHEN LTRIM(RTRIM(ISNULL(r.category_snapshot, N''))) = N''
                OR r.category_snapshot IS NULL
            THEN
                CASE
                    WHEN LOWER(LTRIM(RTRIM(r.delivery_side))) = N'offshore' THEN N'Data Engineering'
                    ELSE N'AIML'
                END
            ELSE r.category_snapshot
        END,
        role_ref = lr.role_name
    FROM pt.draft_resource AS r
    INNER JOIN pt.working_draft AS wd ON wd.draft_id = r.draft_id
    INNER JOIN @LiveRoles AS lr
        ON lr.role_index = ABS(CHECKSUM(r.draft_resource_id)) % 3
    WHERE wd.draft_status = N'Editable'
      AND (
          r.category_snapshot IS NULL
          OR LTRIM(RTRIM(r.category_snapshot)) = N''
          OR r.category_snapshot NOT IN (SELECT category_name FROM @LiveCategories)
          OR LOWER(LTRIM(RTRIM(r.category_snapshot))) LIKE N'fictional%'
          OR r.role_ref IS NULL
          OR LTRIM(RTRIM(r.role_ref)) = N''
          OR r.role_ref NOT IN (SELECT role_name FROM @LiveRoles)
      )
      AND NOT (
          LTRIM(RTRIM(ISNULL(r.category_snapshot, N''))) <> N''
          AND r.category_snapshot IN (SELECT category_name FROM @LiveCategories)
          AND r.role_ref IN (SELECT role_name FROM @LiveRoles)
      );

    DECLARE @updated bigint = @@ROWCOUNT;

    COMMIT TRANSACTION;

    SELECT @updated AS rows_updated, N'Committed' AS transaction_status;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0
        ROLLBACK TRANSACTION;

    SELECT ERROR_NUMBER() AS error_number, ERROR_MESSAGE() AS error_message, N'Rolled back' AS transaction_status;
    THROW;
END CATCH;

GO

/* ----- AFTER ----- */
SET NOCOUNT ON;
IF DB_NAME() <> N'PriceTrack_Dev'
    RETURN;

PRINT N'=== AFTER — legacy fictional / invalid classifications on Editable drafts (expect 0) ===';
SELECT COUNT_BIG(*) AS remaining_invalid_rows
FROM pt.draft_resource AS r
INNER JOIN pt.working_draft AS wd ON wd.draft_id = r.draft_id
WHERE wd.draft_status = N'Editable'
  AND (
      r.category_snapshot IS NULL
      OR LTRIM(RTRIM(r.category_snapshot)) = N''
      OR r.category_snapshot NOT IN (N'Analytics', N'Data Engineering', N'BI', N'AIML')
      OR r.role_ref NOT IN (N'Analyst', N'Senior Analyst', N'Lead Analyst')
  );

PRINT N'=== AFTER — category / role distribution (Editable drafts only) ===';
SELECT
    r.category_snapshot,
    r.role_ref,
    COUNT_BIG(*) AS row_count
FROM pt.draft_resource AS r
INNER JOIN pt.working_draft AS wd ON wd.draft_id = r.draft_id
WHERE wd.draft_status = N'Editable'
GROUP BY r.category_snapshot, r.role_ref
ORDER BY row_count DESC, r.category_snapshot, r.role_ref;

PRINT N'=== AFTER — rates unchanged check (non-null effective rates preserved) ===';
SELECT
    COUNT_BIG(*) AS rows_with_effective_rates,
    SUM(CASE WHEN effective_cost_rate IS NULL OR effective_price_rate IS NULL THEN 1 ELSE 0 END) AS missing_rates_after
FROM pt.draft_resource AS r
INNER JOIN pt.working_draft AS wd ON wd.draft_id = r.draft_id
WHERE wd.draft_status = N'Editable';

PRINT N'Idempotency: re-run UPDATE should report rows_updated = 0 when all rows are roster-valid.';
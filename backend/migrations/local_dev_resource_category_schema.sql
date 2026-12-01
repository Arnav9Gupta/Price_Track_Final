/*
  local_dev_resource_category_schema.sql — SCRIPT 1 of 2 (PriceTrack_Dev only)

  Adds category_snapshot NVARCHAR(128) NULL to:
    pt.draft_resource
    pt.scenario_resource
    pt.version_resource

  Run in SSMS 22 FIRST. Then run local_dev_resource_category_verification.sql (Script 2).

  This script does not SELECT from category_snapshot on user rows.
  Post-check batches use COL_LENGTH / INFORMATION_SCHEMA only (after GO).
*/
SET NOCOUNT ON;

/* ----- Batch A: preflight (no column must exist yet) ----- */
IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS status, DB_NAME() AS current_database;
    RETURN;
END;

IF OBJECT_ID(N'pt.draft_resource', N'U') IS NULL
BEGIN
    THROW 59501, N'Missing pt.draft_resource', 1;
END;

SELECT
    DB_NAME() AS database_name,
    t.name AS table_name,
    COL_LENGTH(N'pt.' + t.name, N'category_snapshot') AS category_snapshot_bytes_before
FROM (VALUES (N'draft_resource'), (N'scenario_resource'), (N'version_resource')) AS x(n)
INNER JOIN sys.tables AS t ON t.name = x.n AND t.schema_id = SCHEMA_ID(N'pt')
ORDER BY t.name;

GO

/* ----- Batch B: add columns only ----- */
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    THROW 59500, N'This script must run on database PriceTrack_Dev only.', 1;
END;

IF OBJECT_ID(N'pt.draft_resource', N'U') IS NULL
BEGIN
    THROW 59501, N'Missing pt.draft_resource', 1;
END;

BEGIN TRY
    BEGIN TRANSACTION;

    IF OBJECT_ID(N'pt.draft_resource', N'U') IS NOT NULL
       AND COL_LENGTH(N'pt.draft_resource', N'category_snapshot') IS NULL
    BEGIN
        ALTER TABLE pt.draft_resource ADD category_snapshot NVARCHAR(128) NULL;
    END;

    IF OBJECT_ID(N'pt.scenario_resource', N'U') IS NOT NULL
       AND COL_LENGTH(N'pt.scenario_resource', N'category_snapshot') IS NULL
    BEGIN
        ALTER TABLE pt.scenario_resource ADD category_snapshot NVARCHAR(128) NULL;
    END;

    IF OBJECT_ID(N'pt.version_resource', N'U') IS NOT NULL
       AND COL_LENGTH(N'pt.version_resource', N'category_snapshot') IS NULL
    BEGIN
        ALTER TABLE pt.version_resource ADD category_snapshot NVARCHAR(128) NULL;
    END;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;

    SELECT
        ERROR_NUMBER() AS error_number,
        ERROR_MESSAGE() AS error_message,
        ERROR_LINE() AS error_line;

    THROW;
END CATCH;

GO

/* ----- Batch C: post-check (separate batch — columns may now exist) ----- */
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS status, DB_NAME() AS current_database;
    RETURN;
END;

SELECT
    t.name AS table_name,
    CASE WHEN COL_LENGTH(N'pt.' + t.name, N'category_snapshot') IS NULL THEN N'missing' ELSE N'present' END AS category_snapshot_column,
    COL_LENGTH(N'pt.' + t.name, N'category_snapshot') AS max_bytes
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
        N'FAILED' AS schema_status,
        N'One or more category_snapshot columns are still missing after Script 1.' AS detail;
    RETURN;
END;

SELECT
    c.TABLE_NAME AS table_name,
    c.COLUMN_NAME,
    c.DATA_TYPE,
    c.CHARACTER_MAXIMUM_LENGTH,
    c.IS_NULLABLE
FROM INFORMATION_SCHEMA.COLUMNS AS c
WHERE c.TABLE_SCHEMA = N'pt'
  AND c.TABLE_NAME IN (N'draft_resource', N'scenario_resource', N'version_resource')
  AND c.COLUMN_NAME = N'category_snapshot'
ORDER BY c.TABLE_NAME;

SELECT N'Script 1 complete. Run local_dev_resource_category_verification.sql next.' AS next_step;

GO
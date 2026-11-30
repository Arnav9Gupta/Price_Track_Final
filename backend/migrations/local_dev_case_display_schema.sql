/*
  local_dev_case_display_schema.sql — SCRIPT 1 of 2 (PriceTrack_Dev only)
  Adds pt.pricing_case.case_display_id (NVARCHAR(16) NULL) when missing.

  Run this script FIRST in SSMS 22. Verify success before Script 2.

  This script never references case_display_id in the same batch as ALTER TABLE ADD.
*/
SET NOCOUNT ON;

/* ----- Batch A: preflight (no case_display_id column references) ----- */
IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS status, DB_NAME() AS current_database;
    RETURN;
END;

IF OBJECT_ID(N'pt.pricing_case', N'U') IS NULL
BEGIN
    THROW 59401, N'Missing pt.pricing_case', 1;
END;

SELECT
    DB_NAME() AS database_name,
    COUNT_BIG(*) AS pricing_case_row_count,
    COL_LENGTH(N'pt.pricing_case', N'case_display_id') AS case_display_id_bytes
FROM pt.pricing_case;

GO

/* ----- Batch B: add column only ----- */
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    THROW 59400, N'This script must run on database PriceTrack_Dev only.', 1;
END;

IF OBJECT_ID(N'pt.pricing_case', N'U') IS NULL
BEGIN
    THROW 59401, N'Missing pt.pricing_case', 1;
END;

BEGIN TRY
    BEGIN TRANSACTION;

    IF COL_LENGTH(N'pt.pricing_case', N'case_display_id') IS NULL
    BEGIN
        ALTER TABLE pt.pricing_case ADD case_display_id NVARCHAR(16) NULL;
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

/* ----- Batch C: post-check (separate batch — column may now exist) ----- */
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS status, DB_NAME() AS current_database;
    RETURN;
END;

IF COL_LENGTH(N'pt.pricing_case', N'case_display_id') IS NULL
BEGIN
    SELECT
        N'FAILED' AS schema_status,
        N'case_display_id column is still missing after Script 1.' AS detail;
    RETURN;
END;

SELECT
    N'OK' AS schema_status,
    COL_LENGTH(N'pt.pricing_case', N'case_display_id') AS data_type_max_bytes,
    DATA_TYPE AS sql_data_type,
    IS_NULLABLE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = N'pt'
  AND TABLE_NAME = N'pricing_case'
  AND COLUMN_NAME = N'case_display_id';

SELECT N'Script 1 complete. Run local_dev_case_display_backfill.sql next.' AS next_step;
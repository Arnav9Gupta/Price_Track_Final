/*
  local_dev_case_display_backfill.sql — SCRIPT 2 of 2 (PriceTrack_Dev only)

  Prerequisites:
    - Script 1 (local_dev_case_display_schema.sql) completed successfully.
    - pt.pricing_case.case_display_id exists.

  Backfills PT-0001..PT-0015, unique index, sequence, insert trigger.
*/
SET NOCOUNT ON;

/* ----- Batch A: prerequisites (column existence via metadata only) ----- */
IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS status, DB_NAME() AS current_database;
    RETURN;
END;

IF COL_LENGTH(N'pt.pricing_case', N'case_display_id') IS NULL
BEGIN
    THROW 59501, N'case_display_id is missing. Run local_dev_case_display_schema.sql first.', 1;
END;

IF OBJECT_ID(N'pt.pricing_case', N'U') IS NULL
BEGIN
    THROW 59502, N'Missing pt.pricing_case', 1;
END;

DECLARE @case_count INT;
SELECT @case_count = COUNT(*) FROM pt.pricing_case;

IF @case_count <> 15
BEGIN
    DECLARE @msg NVARCHAR(400) = CONCAT(
        N'Expected 15 pricing cases; found ', CAST(@case_count AS NVARCHAR(20)), N'.'
    );
    THROW 59503, @msg, 1;
END;

SELECT @case_count AS pricing_case_count;

SELECT
    OBJECT_ID(N'UX_pricing_case_case_display_id', N'IX') AS display_index_object_id,
    OBJECT_ID(N'pt.seq_pricing_case_display', N'SO') AS sequence_object_id,
    OBJECT_ID(N'pt.TR_pricing_case_assign_display_id', N'TR') AS trigger_object_id;

GO

/* ----- Batch B: backfill, index, sequence, trigger ----- */
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    THROW 59500, N'This script must run on database PriceTrack_Dev only.', 1;
END;

IF COL_LENGTH(N'pt.pricing_case', N'case_display_id') IS NULL
BEGIN
    THROW 59501, N'case_display_id is missing. Run local_dev_case_display_schema.sql first.', 1;
END;

BEGIN TRY
    BEGIN TRANSACTION;

    ;WITH ranked AS (
        SELECT
            case_id,
            ROW_NUMBER() OVER (ORDER BY created_at, case_id) AS rn
        FROM pt.pricing_case
    )
    UPDATE pc
    SET case_display_id = CONCAT(N'PT-', RIGHT(CONCAT(N'0000', CAST(r.rn AS NVARCHAR(11))), 4))
    FROM pt.pricing_case AS pc
    INNER JOIN ranked AS r ON r.case_id = pc.case_id
    WHERE pc.case_display_id IS NULL OR LTRIM(RTRIM(pc.case_display_id)) = N'';

    IF NOT EXISTS (
        SELECT 1
        FROM sys.indexes
        WHERE object_id = OBJECT_ID(N'pt.pricing_case')
          AND name = N'UX_pricing_case_case_display_id'
    )
    BEGIN
        CREATE UNIQUE NONCLUSTERED INDEX UX_pricing_case_case_display_id
        ON pt.pricing_case (case_display_id)
        WHERE case_display_id IS NOT NULL;
    END;

    IF OBJECT_ID(N'pt.seq_pricing_case_display', N'SO') IS NULL
    BEGIN
        EXEC(N'
            CREATE SEQUENCE pt.seq_pricing_case_display
                AS INT
                START WITH 1
                INCREMENT BY 1
                MINVALUE 1
                NO CACHE;
        ');
    END;

    DECLARE @max_assigned INT = (
        SELECT COALESCE(MAX(TRY_CAST(SUBSTRING(case_display_id, 4, 8) AS INT)), 0)
        FROM pt.pricing_case
        WHERE case_display_id LIKE N'PT-%'
    );

    DECLARE @restart_sql NVARCHAR(200) = N'
        ALTER SEQUENCE pt.seq_pricing_case_display RESTART WITH '
        + CAST(@max_assigned + 1 AS NVARCHAR(20));
    EXEC sp_executesql @restart_sql;

    IF OBJECT_ID(N'pt.TR_pricing_case_assign_display_id', N'TR') IS NOT NULL
    BEGIN
        DROP TRIGGER pt.TR_pricing_case_assign_display_id;
    END;

    EXEC(N'
CREATE TRIGGER pt.TR_pricing_case_assign_display_id
ON pt.pricing_case
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @case_id UNIQUEIDENTIFIER;
    DECLARE @label NVARCHAR(16);

    DECLARE ins CURSOR LOCAL FAST_FORWARD FOR
        SELECT i.case_id
        FROM inserted AS i
        WHERE i.case_display_id IS NULL OR LTRIM(RTRIM(i.case_display_id)) = N''''
        ORDER BY i.case_id;

    OPEN ins;
    FETCH NEXT FROM ins INTO @case_id;

    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @label = CONCAT(
            N''PT-'',
            RIGHT(
                CONCAT(
                    N''0000'',
                    CAST(NEXT VALUE FOR pt.seq_pricing_case_display AS NVARCHAR(11))
                ),
                4
            )
        );

        UPDATE pt.pricing_case
        SET case_display_id = @label
        WHERE case_id = @case_id
          AND (case_display_id IS NULL OR LTRIM(RTRIM(case_display_id)) = N'''');

        FETCH NEXT FROM ins INTO @case_id;
    END;

    CLOSE ins;
    DEALLOCATE ins;
END;
');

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

/* ----- Batch C: verification (separate batch) ----- */
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS status, DB_NAME() AS current_database;
    RETURN;
END;

IF COL_LENGTH(N'pt.pricing_case', N'case_display_id') IS NULL
BEGIN
    SELECT N'case_display_id missing — Script 2 cannot verify.' AS result;
    RETURN;
END;

SELECT
    case_id,
    case_display_id,
    proposal_number,
    opportunity_id,
    created_at
FROM pt.pricing_case
ORDER BY created_at, case_id;

SELECT COUNT(*) AS total_pricing_cases FROM pt.pricing_case;

SELECT COUNT(*) AS populated_display_id
FROM pt.pricing_case
WHERE case_display_id IS NOT NULL AND LTRIM(RTRIM(case_display_id)) <> N'';

SELECT COUNT(*) AS missing_display_id
FROM pt.pricing_case
WHERE case_display_id IS NULL OR LTRIM(RTRIM(case_display_id)) = N'';

SELECT case_display_id, COUNT(*) AS dup_count
FROM pt.pricing_case
WHERE case_display_id IS NOT NULL
GROUP BY case_display_id
HAVING COUNT(*) > 1;

SELECT
    CAST(s.current_value AS INT) AS sequence_current_value,
    CAST(s.increment AS INT) AS sequence_increment
FROM sys.sequences AS s
WHERE s.name = N'seq_pricing_case_display'
  AND s.schema_id = SCHEMA_ID(N'pt');

SELECT
    i.name AS index_name,
    i.is_unique,
    i.filter_definition
FROM sys.indexes AS i
WHERE i.object_id = OBJECT_ID(N'pt.pricing_case')
  AND i.name = N'UX_pricing_case_case_display_id';

SELECT
    OBJECT_ID(N'pt.TR_pricing_case_assign_display_id', N'TR') AS trigger_object_id;

SELECT N'Expected: populated_display_id=15, missing_display_id=0, no dup_count rows, sequence_current_value=16'
    AS acceptance_check;
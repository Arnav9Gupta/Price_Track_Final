/*
  local_dev_random_experience_backfill.sql
  DATA FIX — PriceTrack_Dev only (local development).

  Replaces legacy experience_snapshot value "Example Mid" on pt.draft_resource
  with one of the four Live roster bands, assigned pseudo-randomly per row using
  CHECKSUM(draft_resource_id) so values are stable and the script is idempotent.

  Does NOT update pt.scenario_resource or pt.version_resource (historical snapshots).

  Run manually in SSMS 22 on PriceTrack_Dev. Review BEFORE result sets, then execute
  the transaction batch, then review AFTER result sets.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

IF OBJECT_ID(N'pt.draft_resource', N'U') IS NULL
BEGIN
    THROW 59801, N'Missing pt.draft_resource', 1;
END;

IF COL_LENGTH(N'pt.draft_resource', N'experience_snapshot') IS NULL
BEGIN
    THROW 59802, N'Missing pt.draft_resource.experience_snapshot', 1;
END;

/* ----- BEFORE: rows targeted for update ----- */
PRINT N'=== BEFORE — experience_snapshot on pt.draft_resource ===';

SELECT
    COUNT_BIG(*) AS draft_resource_rows,
    SUM(
        CASE
            WHEN LOWER(LTRIM(RTRIM(ISNULL(r.experience_snapshot, N'')))) = N'example mid' THEN 1
            ELSE 0
        END
    ) AS example_mid_rows
FROM pt.draft_resource AS r;

PRINT N'=== BEFORE — rows with Example Mid (will be updated) ===';
SELECT
    r.draft_resource_id,
    r.draft_id,
    r.delivery_side,
    r.role_ref,
    r.experience_snapshot AS experience_before
FROM pt.draft_resource AS r
WHERE LOWER(LTRIM(RTRIM(ISNULL(r.experience_snapshot, N'')))) = N'example mid'
ORDER BY r.draft_id, r.delivery_side, r.draft_resource_id;

PRINT N'=== BEFORE — distribution (all draft_resource; roster bands preserved) ===';
SELECT
    REPLACE(LTRIM(RTRIM(ISNULL(r.experience_snapshot, N''))), NCHAR(8211), N'-') AS experience_normalized,
    COUNT_BIG(*) AS row_count
FROM pt.draft_resource AS r
GROUP BY REPLACE(LTRIM(RTRIM(ISNULL(r.experience_snapshot, N''))), NCHAR(8211), N'-')
ORDER BY row_count DESC, experience_normalized;

GO

/* ----- UPDATE (single transaction) ----- */
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    THROW 59800, N'This script must run on database PriceTrack_Dev only.', 1;
END;

BEGIN TRY
    BEGIN TRANSACTION;

    DECLARE @Bands TABLE (
        band_index tinyint NOT NULL PRIMARY KEY,
        experience_label nvarchar(16) NOT NULL
    );

    INSERT INTO @Bands (band_index, experience_label)
    VALUES
        (0, N'0-2 yrs'),
        (1, N'3-5 yrs'),
        (2, N'6-9 yrs'),
        (3, N'10+ yrs');

    UPDATE r
    SET experience_snapshot = b.experience_label
    FROM pt.draft_resource AS r
    INNER JOIN @Bands AS b
        ON b.band_index = ABS(CHECKSUM(r.draft_resource_id)) % 4
    WHERE LOWER(LTRIM(RTRIM(ISNULL(r.experience_snapshot, N'')))) = N'example mid'
      AND REPLACE(LTRIM(RTRIM(r.experience_snapshot)), NCHAR(8211), N'-') NOT IN (
          N'0-2 yrs', N'3-5 yrs', N'6-9 yrs', N'10+ yrs'
      );

    DECLARE @updated bigint = @@ROWCOUNT;

    COMMIT TRANSACTION;

    SELECT
        @updated AS rows_updated_from_example_mid,
        N'Committed' AS transaction_status;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0
        ROLLBACK TRANSACTION;

    SELECT
        ERROR_NUMBER() AS error_number,
        ERROR_MESSAGE() AS error_message,
        N'Rolled back' AS transaction_status;
    THROW;
END CATCH;

GO

/* ----- AFTER: verification ----- */
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    RETURN;

PRINT N'=== AFTER — remaining Example Mid rows (expect 0) ===';
SELECT COUNT_BIG(*) AS remaining_example_mid_rows
FROM pt.draft_resource AS r
WHERE LOWER(LTRIM(RTRIM(ISNULL(r.experience_snapshot, N'')))) = N'example mid';

PRINT N'=== AFTER — experience distribution on pt.draft_resource ===';
SELECT
    REPLACE(LTRIM(RTRIM(ISNULL(r.experience_snapshot, N''))), NCHAR(8211), N'-') AS experience_normalized,
    COUNT_BIG(*) AS row_count
FROM pt.draft_resource AS r
GROUP BY REPLACE(LTRIM(RTRIM(ISNULL(r.experience_snapshot, N''))), NCHAR(8211), N'-')
ORDER BY row_count DESC, experience_normalized;

PRINT N'=== AFTER — rows outside Live roster (informational; not modified by this script) ===';
SELECT
    r.draft_resource_id,
    r.draft_id,
    r.delivery_side,
    r.role_ref,
    r.experience_snapshot
FROM pt.draft_resource AS r
WHERE
    r.experience_snapshot IS NOT NULL
    AND LTRIM(RTRIM(r.experience_snapshot)) <> N''
    AND REPLACE(LTRIM(RTRIM(r.experience_snapshot)), NCHAR(8211), N'-') NOT IN (
        N'0-2 yrs', N'3-5 yrs', N'6-9 yrs', N'10+ yrs'
    )
ORDER BY r.draft_resource_id;

PRINT N'=== Idempotency check: re-run should report rows_updated_from_example_mid = 0 ===';
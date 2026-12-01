/*
  local_dev_resource_category_correction_apply.sql
  DATA FIX — PriceTrack_Dev only.

  Run ONLY after approving local_dev_resource_category_correction.sql preview.

  Sets category_snapshot = N'Data Engineering' for eligible Offshore rows
  currently AIML due to backfill bug. Preserves role, experience, rates, effort.

  Set @CONFIRM_APPLY = 1 to execute UPDATE; 0 runs verification counts only.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

DECLARE @CONFIRM_APPLY bit = 0; /* Change to 1 after preview approval */

IF @CONFIRM_APPLY = 0
BEGIN
    SELECT
        N'SET @CONFIRM_APPLY = 1 to run UPDATE' AS instruction,
        COUNT_BIG(*) AS eligible_offshore_aiml_rows
    FROM pt.pricing_case AS pc
    INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    INNER JOIN pt.draft_resource AS r ON r.draft_id = wd.draft_id
    WHERE wd.draft_status = N'Editable'
      AND LOWER(LTRIM(RTRIM(pc.case_status))) NOT LIKE N'%approved%'
      AND LOWER(LTRIM(RTRIM(pc.case_status))) NOT LIKE N'%submit%'
      AND LOWER(LTRIM(RTRIM(r.delivery_side))) = N'offshore'
      AND LTRIM(RTRIM(ISNULL(r.category_snapshot, N''))) = N'AIML';

    RETURN;
END;

BEGIN TRY
    BEGIN TRANSACTION;

    UPDATE r
    SET category_snapshot = N'Data Engineering'
    FROM pt.draft_resource AS r
    INNER JOIN pt.working_draft AS wd ON wd.draft_id = r.draft_id
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = wd.case_id
    WHERE wd.draft_status = N'Editable'
      AND LOWER(LTRIM(RTRIM(pc.case_status))) NOT LIKE N'%approved%'
      AND LOWER(LTRIM(RTRIM(pc.case_status))) NOT LIKE N'%submit%'
      AND LOWER(LTRIM(RTRIM(r.delivery_side))) = N'offshore'
      AND LTRIM(RTRIM(ISNULL(r.category_snapshot, N''))) = N'AIML';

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

SET NOCOUNT ON;
IF DB_NAME() <> N'PriceTrack_Dev'
    RETURN;

PRINT N'=== AFTER — Offshore AIML remaining (expect 0 on eligible drafts) ===';
SELECT COUNT_BIG(*) AS offshore_aiml_editable_non_submit
FROM pt.draft_resource AS r
INNER JOIN pt.working_draft AS wd ON wd.draft_id = r.draft_id
INNER JOIN pt.pricing_case AS pc ON pc.case_id = wd.case_id
WHERE wd.draft_status = N'Editable'
  AND LOWER(LTRIM(RTRIM(pc.case_status))) NOT LIKE N'%approved%'
  AND LOWER(LTRIM(RTRIM(pc.case_status))) NOT LIKE N'%submit%'
  AND LOWER(LTRIM(RTRIM(r.delivery_side))) = N'offshore'
  AND LTRIM(RTRIM(r.category_snapshot)) = N'AIML';

PRINT N'=== AFTER — distribution by delivery side and category ===';
SELECT
    LOWER(LTRIM(RTRIM(r.delivery_side))) AS delivery_side,
    r.category_snapshot,
    COUNT_BIG(*) AS row_count
FROM pt.draft_resource AS r
INNER JOIN pt.working_draft AS wd ON wd.draft_id = r.draft_id
GROUP BY LOWER(LTRIM(RTRIM(r.delivery_side))), r.category_snapshot
ORDER BY delivery_side, row_count DESC;

PRINT N'=== AFTER — rates preserved ===';
SELECT
    COUNT_BIG(*) AS offshore_de_rows,
    SUM(CASE WHEN effective_cost_rate IS NULL OR effective_price_rate IS NULL THEN 1 ELSE 0 END) AS missing_rates
FROM pt.draft_resource AS r
WHERE LOWER(LTRIM(RTRIM(r.delivery_side))) = N'offshore'
  AND r.category_snapshot = N'Data Engineering';
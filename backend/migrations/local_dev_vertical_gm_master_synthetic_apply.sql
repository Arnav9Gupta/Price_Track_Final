/*
  APPLY — illustrative vertical GM ratios; idempotent.
*/
SET NOCOUNT ON;
DECLARE @CONFIRM_APPLY bit = 0;
IF DB_NAME() <> N'PriceTrack_Dev' THROW 60000, N'PriceTrack_Dev only.', 1;
IF @CONFIRM_APPLY = 0 BEGIN SELECT N'Skipped' AS transaction_status; RETURN; END;
DECLARE @rows bigint = 0;
BEGIN TRY
    BEGIN TRANSACTION;
    ;WITH seed AS (
        SELECT * FROM (VALUES
            (N'TMT', CAST(0.70 AS DECIMAL(19,6)), CAST(0.72 AS DECIMAL(19,6)), CAST(0.71 AS DECIMAL(19,6))),
            (N'RAI', 0.68, 0.70, 0.69),
            (N'RCM', 0.67, 0.69, 0.68),
            (N'HLS', 0.71, 0.73, 0.72),
            (N'CI', 0.69, 0.71, 0.70),
            (N'ME', 0.66, 0.68, 0.67),
            (N'Others', 0.65, 0.67, 0.66),
            (N'HLS - Analytics', 0.71, 0.73, 0.72)
        ) AS v(project_vertical, onshore_gm_ratio, offshore_gm_ratio, overall_gm_ratio)
    )
    INSERT INTO pt.vertical_gm_ratio (project_vertical, onshore_gm_ratio, offshore_gm_ratio, overall_gm_ratio)
    SELECT s.project_vertical, s.onshore_gm_ratio, s.offshore_gm_ratio, s.overall_gm_ratio
    FROM seed s
    WHERE NOT EXISTS (SELECT 1 FROM pt.vertical_gm_ratio v WHERE v.project_vertical = s.project_vertical);
    SET @rows = @@ROWCOUNT;
    COMMIT TRANSACTION;
    SELECT @rows AS rows_inserted, N'Committed' AS transaction_status;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
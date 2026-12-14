/*
  local_dev_vertical_gm_master_ratios_apply.sql
  APPLY — MERGE approved Vertical GM Master ratios (7 rows). Idempotent.
  Preview with local_dev_vertical_gm_master_ratios_preview.sql first.
  Set @CONFIRM_APPLY = 1 to commit. PriceTrack_Dev only.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;
DECLARE @CONFIRM_APPLY bit = 0;
IF DB_NAME() <> N'PriceTrack_Dev' THROW 60100, N'PriceTrack_Dev only.', 1;
IF OBJECT_ID(N'pt.vertical_gm_ratio', N'U') IS NULL
    THROW 60101, N'Run local_dev_vertical_gm_master_schema_apply.sql first.', 1;
IF @CONFIRM_APPLY = 0 BEGIN SELECT N'Skipped (set @CONFIRM_APPLY = 1)' AS transaction_status; RETURN; END;

BEGIN TRY
    BEGIN TRANSACTION;
    ;WITH approved AS (
        SELECT * FROM (VALUES
            (N'TMT', CAST(0.720952 AS DECIMAL(19, 6)), CAST(0.825735 AS DECIMAL(19, 6)), CAST(0.816383 AS DECIMAL(19, 6))),
            (N'RAI', 0.800000, 0.800000, 0.800000),
            (N'RCM', 0.704922, 0.796814, 0.784152),
            (N'HLS - CI', 0.800000, 0.800000, 0.800000),
            (N'ME', 0.800000, 0.800000, 0.800000),
            (N'Others', 0.800000, 0.800000, 0.800000),
            (N'HLS - Analytics', 0.800000, 0.800000, 0.800000)
        ) AS v(project_vertical, onshore_gm_ratio, offshore_gm_ratio, overall_gm_ratio)
    )
    MERGE pt.vertical_gm_ratio AS t
    USING approved AS s ON t.project_vertical = s.project_vertical
    WHEN MATCHED AND (
        t.onshore_gm_ratio <> s.onshore_gm_ratio
        OR t.offshore_gm_ratio <> s.offshore_gm_ratio
        OR t.overall_gm_ratio <> s.overall_gm_ratio
    ) THEN UPDATE SET
        onshore_gm_ratio = s.onshore_gm_ratio,
        offshore_gm_ratio = s.offshore_gm_ratio,
        overall_gm_ratio = s.overall_gm_ratio,
        updated_at = SYSUTCDATETIME()
    WHEN NOT MATCHED BY TARGET THEN
        INSERT (project_vertical, onshore_gm_ratio, offshore_gm_ratio, overall_gm_ratio, updated_at)
        VALUES (s.project_vertical, s.onshore_gm_ratio, s.offshore_gm_ratio, s.overall_gm_ratio, SYSUTCDATETIME());
    COMMIT TRANSACTION;
    SELECT N'Committed' AS transaction_status;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
GO
/*
  local_dev_vertical_gm_master_ratios_verify.sql — post-apply read-only checks.
*/
SET NOCOUNT ON;
IF DB_NAME() <> N'PriceTrack_Dev' BEGIN SELECT N'Wrong database' AS warning; RETURN; END;
SELECT COUNT(*) AS row_count FROM pt.vertical_gm_ratio;
SELECT COUNT(*) AS approved_row_count
FROM pt.vertical_gm_ratio
WHERE project_vertical IN (
    N'TMT', N'RAI', N'RCM', N'HLS - CI', N'ME', N'Others', N'HLS - Analytics'
);
SELECT N'Run local_dev_vertical_gm_master_ratios_preview.sql — all status must be ok' AS next_step;
/*
  local_dev_vertical_gm_master_ratios_preview.sql
  READ-ONLY — compare deployed pt.vertical_gm_ratio to approved normalization factors.
  PriceTrack_Dev only.
*/
SET NOCOUNT ON;
IF DB_NAME() <> N'PriceTrack_Dev' BEGIN SELECT N'Wrong database' AS warning, DB_NAME() AS current_database; RETURN; END;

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
SELECT
    a.project_vertical,
    a.onshore_gm_ratio AS approved_onshore,
    v.onshore_gm_ratio AS deployed_onshore,
    a.offshore_gm_ratio AS approved_offshore,
    v.offshore_gm_ratio AS deployed_offshore,
    a.overall_gm_ratio AS approved_overall,
    v.overall_gm_ratio AS deployed_overall,
    CASE WHEN v.project_vertical IS NULL THEN N'missing_row'
         WHEN v.onshore_gm_ratio <> a.onshore_gm_ratio
           OR v.offshore_gm_ratio <> a.offshore_gm_ratio
           OR v.overall_gm_ratio <> a.overall_gm_ratio THEN N'ratio_mismatch'
         ELSE N'ok' END AS status
FROM approved AS a
LEFT JOIN pt.vertical_gm_ratio AS v ON v.project_vertical = a.project_vertical
ORDER BY a.project_vertical;

SELECT v.project_vertical AS orphan_deployed_row
FROM pt.vertical_gm_ratio AS v
WHERE v.project_vertical NOT IN (
    N'TMT', N'RAI', N'RCM', N'HLS - CI', N'ME', N'Others', N'HLS - Analytics',
    N'HLS', N'CI' /* legacy names — review before delete */
);
/*
  READ-ONLY — illustrative development GM ratios (not company policy).
*/
SET NOCOUNT ON;
IF DB_NAME() <> N'PriceTrack_Dev' RETURN;
IF OBJECT_ID(N'pt.vertical_gm_ratio', N'U') IS NULL
    SELECT N'Run vertical_gm_master_schema_apply.sql first' AS blocker;
ELSE
    SELECT project_vertical, onshore_gm_ratio, offshore_gm_ratio, overall_gm_ratio FROM pt.vertical_gm_ratio ORDER BY project_vertical;

DECLARE @proposed TABLE (
    project_vertical NVARCHAR(128) PRIMARY KEY,
    onshore_gm_ratio DECIMAL(19,6),
    offshore_gm_ratio DECIMAL(19,6),
    overall_gm_ratio DECIMAL(19,6),
    derivation NVARCHAR(256));
INSERT INTO @proposed VALUES
(N'TMT', 0.70, 0.72, 0.71, N'Synthetic dev illustration'),
(N'RAI', 0.68, 0.70, 0.69, N'Synthetic dev illustration'),
(N'RCM', 0.67, 0.69, 0.68, N'Synthetic dev illustration'),
(N'HLS', 0.71, 0.73, 0.72, N'Synthetic dev illustration'),
(N'CI', 0.69, 0.71, 0.70, N'Synthetic dev illustration'),
(N'ME', 0.66, 0.68, 0.67, N'Synthetic dev illustration'),
(N'Others', 0.65, 0.67, 0.66, N'Synthetic dev illustration'),
(N'HLS - Analytics', 0.71, 0.73, 0.72, N'Synthetic dev illustration');
SELECT p.*, CASE WHEN v.project_vertical IS NOT NULL THEN N'existing' ELSE N'proposed insert' END AS status
FROM @proposed p
LEFT JOIN pt.vertical_gm_ratio v ON v.project_vertical = p.project_vertical;
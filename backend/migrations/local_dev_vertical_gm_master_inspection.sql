/*
  local_dev_vertical_gm_master_inspection.sql — READ-ONLY FIN-07 Vertical GM Master checks.
  PriceTrack_Dev only.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

IF OBJECT_ID(N'pt.vertical_gm_ratio', N'U') IS NULL
BEGIN
    SELECT N'pt.vertical_gm_ratio missing' AS status;
    RETURN;
END;

SELECT
    project_vertical,
    onshore_gm_ratio,
    offshore_gm_ratio,
    overall_gm_ratio,
    updated_at
FROM pt.vertical_gm_ratio
ORDER BY project_vertical;

SELECT
    wd.vertical AS working_draft_vertical,
    COUNT(*) AS editable_draft_count,
    MAX(vgm.project_vertical) AS matched_master_vertical,
    CASE WHEN MAX(vgm.project_vertical) IS NULL THEN N'FIN-07: no master row' ELSE N'configured' END AS gm_master_status
FROM pt.working_draft AS wd
LEFT JOIN pt.vertical_gm_ratio AS vgm ON vgm.project_vertical = wd.vertical
WHERE wd.draft_status = N'Editable'
GROUP BY wd.vertical
ORDER BY wd.vertical;
/*
  local_dev_vertical_gm_master_inspection.sql — READ-ONLY FIN-07 Vertical GM Master checks.
*/
SET NOCOUNT ON;

IF OBJECT_ID(N'pt.vertical_gm_ratio', N'U') IS NULL
BEGIN
    SELECT N'pt.vertical_gm_ratio missing' AS status;
    RETURN;
END;

SELECT vertical_name, onshore_gm_ratio, offshore_gm_ratio, overall_gm_ratio, effective_from, effective_to
FROM pt.vertical_gm_ratio
ORDER BY vertical_name;

SELECT
    wd.vertical AS working_draft_vertical,
    COUNT(*) AS editable_draft_count,
    MAX(vgm.vertical_name) AS matched_master_vertical,
    CASE WHEN MAX(vgm.vertical_name) IS NULL THEN N'FIN-07: no master row' ELSE N'configured' END AS gm_master_status
FROM pt.working_draft AS wd
LEFT JOIN pt.vertical_gm_ratio AS vgm
    ON vgm.vertical_name = wd.vertical
   AND (vgm.effective_to IS NULL OR vgm.effective_to >= CAST(SYSUTCDATETIME() AS date))
WHERE wd.draft_status = N'Editable'
GROUP BY wd.vertical
ORDER BY wd.vertical;
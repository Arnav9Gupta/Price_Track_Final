/*
  local_dev_opportunity_project_vertical_inspection.sql
  READ-ONLY — all pricing cases: vertical source and Vertical GM Master match.
  Salesforce rows: dbo.salesforce_opportunities on PriceTrack_Dev (if present).
*/
SET NOCOUNT ON;
IF DB_NAME() <> N'PriceTrack_Dev' BEGIN SELECT N'Wrong database' AS warning, DB_NAME() AS current_database; RETURN; END;

SELECT
    pc.proposal_number,
    o.[Opportunity Type] AS opportunity_type,
    wd.vertical AS working_draft_vertical,
    o.[Sub-Vertical SF] AS salesforce_sub_vertical,
    CASE
        WHEN wd.vertical IS NOT NULL
             AND wd.vertical NOT LIKE N'%Provisional sandbox%'
             AND vgm_w.project_vertical IS NOT NULL THEN N'working_draft.vertical'
        WHEN (wd.vertical IS NULL OR wd.vertical LIKE N'%Provisional sandbox%')
             AND vgm_s.project_vertical IS NOT NULL THEN N'salesforce.sub_vertical'
        WHEN wd.vertical IS NOT NULL AND wd.vertical NOT LIKE N'%Provisional sandbox%' THEN N'working_draft.vertical_unmatched'
        WHEN NULLIF(LTRIM(RTRIM(o.[Sub-Vertical SF])), N'') IS NOT NULL THEN N'salesforce.sub_vertical_unmatched'
        ELSE N'unconfigured'
    END AS vertical_source,
    COALESCE(
        CASE WHEN wd.vertical NOT LIKE N'%Provisional sandbox%' THEN vgm_w.project_vertical END,
        vgm_s.project_vertical
    ) AS matched_master_vertical,
    COALESCE(vgm_m.onshore_gm_ratio, vgm_w.onshore_gm_ratio, vgm_s.onshore_gm_ratio) AS onshore_gm_ratio,
    COALESCE(vgm_m.offshore_gm_ratio, vgm_w.offshore_gm_ratio, vgm_s.offshore_gm_ratio) AS offshore_gm_ratio,
    COALESCE(vgm_m.overall_gm_ratio, vgm_w.overall_gm_ratio, vgm_s.overall_gm_ratio) AS overall_gm_ratio,
    CASE
        WHEN COALESCE(
            CASE WHEN wd.vertical NOT LIKE N'%Provisional sandbox%' THEN vgm_w.project_vertical END,
            vgm_s.project_vertical
        ) IS NULL THEN N'missing_vertical_or_master'
        WHEN COALESCE(vgm_m.overall_gm_ratio, vgm_w.overall_gm_ratio, vgm_s.overall_gm_ratio) IS NULL THEN N'master_row_missing'
        ELSE N'gm_master_ready'
    END AS mapping_status
FROM pt.pricing_case AS pc
LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
LEFT JOIN dbo.salesforce_opportunities AS o ON o.[Opportunity ID] = pc.opportunity_id
LEFT JOIN pt.vertical_gm_ratio AS vgm_w ON vgm_w.project_vertical = wd.vertical
LEFT JOIN pt.vertical_gm_ratio AS vgm_s ON vgm_s.project_vertical = NULLIF(LTRIM(RTRIM(o.[Sub-Vertical SF])), N'')
LEFT JOIN pt.vertical_gm_ratio AS vgm_m ON vgm_m.project_vertical = COALESCE(
    CASE WHEN wd.vertical NOT LIKE N'%Provisional sandbox%' THEN vgm_w.project_vertical END,
    vgm_s.project_vertical
)
ORDER BY pc.proposal_number, pc.case_id;
/*
  local_dev_demo_project_vertical_mapping_preview.sql
  READ-ONLY proposed working_draft.vertical corrections for demo opportunities.

  DO NOT APPLY automatically. Review mapping_status from
  local_dev_opportunity_project_vertical_inspection.sql, fill proposed_project_vertical
  only where authoritative (SF sub-vertical exact master key, or your approved mapping),
  then run local_dev_demo_project_vertical_mapping_apply.sql with @CONFIRM_APPLY = 1.

  This script does NOT default unknown verticals to Others or 0.8.
*/
SET NOCOUNT ON;
IF DB_NAME() <> N'PriceTrack_Dev' BEGIN SELECT N'Wrong database' AS warning; RETURN; END;

;WITH cases AS (
    SELECT
        pc.case_id,
        pc.proposal_number,
        wd.vertical AS current_draft_vertical,
        NULLIF(LTRIM(RTRIM(o.[Sub-Vertical SF])), N'') AS salesforce_sub_vertical,
        o.[Opportunity Type] AS opportunity_type
    FROM pt.pricing_case AS pc
    LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    LEFT JOIN dbo.salesforce_opportunities AS o ON o.[Opportunity ID] = pc.opportunity_id
),
proposed AS (
    SELECT
        c.*,
        CAST(NULL AS nvarchar(128)) AS proposed_project_vertical,
        CAST(N'REVIEW_REQUIRED — set proposed_project_vertical before apply' AS nvarchar(256)) AS proposal_note
    FROM cases AS c
)
SELECT
    p.proposal_number,
    p.opportunity_type,
    p.current_draft_vertical,
    p.salesforce_sub_vertical,
    p.proposed_project_vertical,
    vgm.project_vertical AS master_match_for_proposed,
    p.proposal_note
FROM proposed AS p
LEFT JOIN pt.vertical_gm_ratio AS vgm ON vgm.project_vertical = p.proposed_project_vertical
ORDER BY p.proposal_number;

/* Example (commented): after review, PT5A-2026-0001 might map draft vertical to TMT
   if Salesforce sub-vertical is exactly N'TMT' — verify in inspection output first.
*/
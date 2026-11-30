/*
  local_dev_opportunity_data_inspection.sql
  READ-ONLY — PriceTrack_Dev only.
  Reports the 15 pricing cases and field coverage for Live Mode cards + Case Summary.
  Share full result sets with the development agent before any data update script.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

/* ----- Pricing cases (expect 15) ----- */
SELECT
    pc.case_id,
    pc.opportunity_id,
    pc.proposal_number,
    pc.case_status,
    pc.created_at
FROM pt.pricing_case AS pc
ORDER BY pc.created_at, pc.case_id;

SELECT COUNT_BIG(*) AS pricing_case_count FROM pt.pricing_case;

/* ----- Salesforce opportunity fields (card + Case Summary row 1–2) ----- */
SELECT
    pc.case_id,
    pc.opportunity_id AS pricing_case_opportunity_id,
    o.[Opportunity ID] AS sf_opportunity_id,
    o.[Opportunity Name] AS opportunity_name,
    o.[Proposal Number] AS proposal_number,
    o.[Account Name] AS account_name,
    o.[Order Value] AS order_value,
    o.[Opportunity Type] AS opportunity_type,
    o.[Engagement Model] AS engagement_model,
    o.[Primary Capability] AS primary_capability,
    o.[Sub-Vertical SF] AS sub_vertical,
    o.[Region] AS region,
    o.[Close Date] AS close_date,
    o.[Project Tenure] AS project_tenure,
    o.[Stage Name] AS stage_name,
    o.[Opportunity Owner Name] AS opportunity_owner_name,
    o.[Opportunity Owner ID] AS opportunity_owner_id
FROM pt.pricing_case AS pc
LEFT JOIN dbo.salesforce_opportunities AS o
    ON o.[Opportunity ID] = pc.opportunity_id
ORDER BY pc.created_at, pc.case_id;

/* Missing-values summary per required UI field */
;WITH joined AS (
    SELECT
        pc.case_id,
        o.[Account Name] AS account_name,
        o.[Order Value] AS order_value,
        o.[Opportunity Type] AS opportunity_type,
        o.[Engagement Model] AS engagement_model,
        o.[Primary Capability] AS primary_capability,
        o.[Sub-Vertical SF] AS sub_vertical,
        o.[Region] AS region,
        o.[Close Date] AS close_date,
        o.[Project Tenure] AS project_tenure,
        o.[Stage Name] AS stage_name,
        o.[Opportunity Owner Name] AS opportunity_owner_name
    FROM pt.pricing_case AS pc
    LEFT JOIN dbo.salesforce_opportunities AS o
        ON o.[Opportunity ID] = pc.opportunity_id
)
SELECT N'account_name' AS field_name, SUM(CASE WHEN NULLIF(LTRIM(RTRIM(account_name)), N'') IS NULL THEN 1 ELSE 0 END) AS missing_cases
FROM joined
UNION ALL SELECT N'order_value', SUM(CASE WHEN NULLIF(LTRIM(RTRIM(order_value)), N'') IS NULL THEN 1 ELSE 0 END) FROM joined
UNION ALL SELECT N'opportunity_type', SUM(CASE WHEN NULLIF(LTRIM(RTRIM(opportunity_type)), N'') IS NULL THEN 1 ELSE 0 END) FROM joined
UNION ALL SELECT N'engagement_model', SUM(CASE WHEN NULLIF(LTRIM(RTRIM(engagement_model)), N'') IS NULL THEN 1 ELSE 0 END) FROM joined
UNION ALL SELECT N'primary_capability', SUM(CASE WHEN NULLIF(LTRIM(RTRIM(primary_capability)), N'') IS NULL THEN 1 ELSE 0 END) FROM joined
UNION ALL SELECT N'sub_vertical', SUM(CASE WHEN NULLIF(LTRIM(RTRIM(sub_vertical)), N'') IS NULL THEN 1 ELSE 0 END) FROM joined
UNION ALL SELECT N'region', SUM(CASE WHEN NULLIF(LTRIM(RTRIM(region)), N'') IS NULL THEN 1 ELSE 0 END) FROM joined
UNION ALL SELECT N'close_date', SUM(CASE WHEN close_date IS NULL THEN 1 ELSE 0 END) FROM joined
UNION ALL SELECT N'project_tenure', SUM(CASE WHEN NULLIF(LTRIM(RTRIM(project_tenure)), N'') IS NULL THEN 1 ELSE 0 END) FROM joined
UNION ALL SELECT N'stage_name', SUM(CASE WHEN NULLIF(LTRIM(RTRIM(stage_name)), N'') IS NULL THEN 1 ELSE 0 END) FROM joined
UNION ALL SELECT N'opportunity_owner_name', SUM(CASE WHEN NULLIF(LTRIM(RTRIM(opportunity_owner_name)), N'') IS NULL THEN 1 ELSE 0 END) FROM joined;

/* ----- Working draft vertical (Mapping BU surrogate) ----- */
SELECT
    pc.case_id,
    wd.vertical,
    wd.currency_code,
    wd.updated_at
FROM pt.pricing_case AS pc
LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
ORDER BY pc.case_id;

/* ----- Latest pricing version per case ----- */
SELECT
    pc.case_id,
    v.version_number,
    v.version_status,
    v.captured_at
FROM pt.pricing_case AS pc
OUTER APPLY (
    SELECT TOP (1) pv.version_number, pv.version_status, pv.captured_at
    FROM pt.pricing_version AS pv
    WHERE pv.case_id = pc.case_id
    ORDER BY pv.version_number DESC
) AS v
ORDER BY pc.case_id;

/* ----- Case assignments (Mapping roles) ----- */
SELECT
    ca.case_id,
    ca.assignment_role,
    u.email,
    u.display_name
FROM pt.case_assignment AS ca
JOIN dbo.auth_users AS u ON u.id = ca.user_id
WHERE ca.case_id IN (SELECT case_id FROM pt.pricing_case)
ORDER BY ca.case_id, ca.assignment_role;

SELECT DISTINCT ca.assignment_role
FROM pt.case_assignment AS ca
WHERE ca.case_id IN (SELECT case_id FROM pt.pricing_case)
ORDER BY ca.assignment_role;

/* ----- Orphan opportunities linked from cases ----- */
SELECT pc.case_id, pc.opportunity_id
FROM pt.pricing_case AS pc
LEFT JOIN dbo.salesforce_opportunities AS o ON o.[Opportunity ID] = pc.opportunity_id
WHERE o.[Opportunity ID] IS NULL;
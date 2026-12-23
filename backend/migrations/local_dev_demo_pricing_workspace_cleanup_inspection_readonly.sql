/*
  local_dev_demo_pricing_workspace_cleanup_inspection_readonly.sql
  READ-ONLY — PriceTrack_Dev: verified 15-case demo inventory + workspace cleanup eligibility.
  Salesforce: [sandbox_project-track].dbo.salesforce_opportunities (not dbo in PriceTrack_Dev).
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

IF @@TRANCOUNT > 0 OR XACT_STATE() <> 0
BEGIN
    SELECT N'Current session has an open transaction' AS blocker, @@TRANCOUNT AS session_tran_count, XACT_STATE() AS xact_state;
    RETURN;
END;

IF OBJECT_ID(N'[sandbox_project-track].dbo.salesforce_opportunities', N'U') IS NULL
BEGIN
    SELECT N'sandbox_project-track.dbo.salesforce_opportunities not visible' AS blocker;
    RETURN;
END;

DECLARE @DemoInventory TABLE (
    proposal_number nvarchar(64) NOT NULL PRIMARY KEY,
    expected_case_id uniqueidentifier NOT NULL,
    inventory_scope nvarchar(32) NOT NULL,
    expected_case_status nvarchar(32) NOT NULL,
    expected_resource_rows int NOT NULL,
    expected_dac_rows int NOT NULL
);

INSERT INTO @DemoInventory (
    proposal_number, expected_case_id, inventory_scope, expected_case_status, expected_resource_rows, expected_dac_rows
)
VALUES
    (N'PT5A-2026-0001', 'E44070B4-C7CD-51A9-BE17-F01816D3C9DA', N'PROTECTED_APPROVED', N'Approved', 8, 7),
    (N'PT5A-2026-0002', 'D6664878-5E84-55B0-9AE3-A640A887A41D', N'PROTECTED_APPROVED', N'Approved', 4, 7),
    (N'PT5A-2026-0003', '4CC647A8-0FF6-574E-9225-2D9235C1BE11', N'CLEANUP_DRAFT', N'Draft', 4, 1),
    (N'PT5A-2026-0004', '25C6BD58-ED05-5F5C-8531-38B113C522F7', N'CLEANUP_DRAFT', N'Draft', 2, 1),
    (N'PT5A-2026-0005', '76D962F2-A15F-5CE4-B508-2C051ECF49ED', N'CLEANUP_DRAFT', N'Draft', 2, 1),
    (N'PT5A-2026-0006', '582C7D3A-75C1-5741-AA25-30C6653C2BA7', N'CLEANUP_DRAFT', N'Draft', 2, 1),
    (N'PT5A-2026-0007', 'DB782C22-9DFD-5746-9A6B-EF1ED00EF714', N'CLEANUP_DRAFT', N'Draft', 3, 1),
    (N'PT5A-2026-0008', 'F78672C8-814E-5492-8E3C-9DD06EE3E4E8', N'CLEANUP_DRAFT', N'Draft', 2, 1),
    (N'PT5A-2026-0009', 'E0A3CAB2-00ED-527D-A932-6831536F5A48', N'CLEANUP_DRAFT', N'Draft', 2, 1),
    (N'PT5A-2026-0010', 'AEE30B7F-C5F1-5A1D-961F-FCE5880AB609', N'CLEANUP_SUBMITTED', N'Submitted', 2, 7),
    (N'PT5A-2026-0011', 'FE1B7EF1-D27E-5274-BB85-1C28481E6239', N'PROTECTED_APPROVED', N'Approved', 2, 7),
    (N'PT5A-2026-0012', '743AA71E-B899-56AF-B1B7-F927277B051C', N'CLEANUP_SUBMITTED', N'Submitted', 2, 1),
    (N'PT5A-2026-0013', '6AB4A07E-C942-59F9-AA86-DA8A13A0BF86', N'PROTECTED_APPROVED', N'Approved', 2, 1),
    (N'PT5A-2026-0014', 'F95A04CE-AD46-555B-A1DE-CF788583EF57', N'CLEANUP_SUBMITTED', N'Submitted', 2, 1),
    (N'PT5A-2026-0015', '1B2F8549-DCE5-55CD-B960-BD0E3A88AE4D', N'CLEANUP_SUBMITTED', N'Submitted', 2, 1);

SELECT COUNT_BIG(*) AS demo_inventory_count FROM @DemoInventory;

PRINT N'=== Inventory identity validation (expect 1 match per proposal, case_id exact) ===';
SELECT
    i.proposal_number,
    i.expected_case_id,
    COUNT_BIG(pc.case_id) AS pricing_case_rows,
    MAX(CONVERT(uniqueidentifier, pc.case_id)) AS actual_case_id,
    CASE WHEN COUNT_BIG(pc.case_id) = 1 AND MAX(pc.case_id) = i.expected_case_id THEN N'OK' ELSE N'MISMATCH' END AS case_id_check
FROM @DemoInventory AS i
LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = i.proposal_number
GROUP BY i.proposal_number, i.expected_case_id
ORDER BY i.proposal_number;

;WITH sf AS (
    SELECT
        UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity ID]))), N'')) AS opp_id_norm,
        CONVERT(nvarchar(4000), sf.[Opportunity ID]) AS opportunity_id,
        sf.[Opportunity Type] AS salesforce_opportunity_type,
        sf.[Order Value] AS order_value
    FROM [sandbox_project-track].dbo.salesforce_opportunities AS sf
),
per_case AS (
    SELECT
        i.proposal_number,
        i.expected_case_id,
        i.inventory_scope,
        i.expected_case_status,
        i.expected_resource_rows,
        i.expected_dac_rows,
        pc.case_id,
        pc.opportunity_id,
        sf.opportunity_id AS sf_opportunity_id,
        sf.salesforce_opportunity_type,
        sf.order_value AS salesforce_order_value,
        pc.case_status,
        wd.draft_id,
        wd.draft_status,
        wd.saved_at AS draft_saved_at,
        wd.saved_revision AS draft_saved_revision,
        CAST((
            SELECT COUNT_BIG(*)
            FROM pt.working_draft AS wd2
            WHERE wd2.case_id = pc.case_id
        ) AS bigint) AS working_draft_row_count,
        CAST((
            SELECT MAX(pv.version_number)
            FROM pt.pricing_version AS pv
            WHERE pv.case_id = pc.case_id
        ) AS int) AS current_version_number,
        CAST((
            SELECT TOP (1) pv.version_status
            FROM pt.pricing_version AS pv
            WHERE pv.case_id = pc.case_id
            ORDER BY pv.version_number DESC
        ) AS nvarchar(64)) AS current_version_status,
        CAST((
            SELECT COUNT_BIG(*)
            FROM pt.pricing_version AS pv
            WHERE pv.case_id = pc.case_id AND pv.version_number = 1 AND pv.version_status = N'Submitted'
        ) AS bigint) AS v1_submitted_count,
        CAST((
            SELECT COUNT_BIG(*)
            FROM pt.pricing_version AS pv
            WHERE pv.case_id = pc.case_id
        ) AS bigint) AS historical_version_count,
        CAST((
            SELECT COUNT_BIG(*)
            FROM pt.pricing_version AS pv
            WHERE pv.case_id = pc.case_id AND pv.version_status = N'Submitted'
        ) AS bigint) AS submitted_version_count,
        CAST((
            SELECT COUNT_BIG(*)
            FROM pt.pricing_version AS pv
            WHERE pv.case_id = pc.case_id AND pv.version_status = N'Approved'
        ) AS bigint) AS approved_version_count,
        CAST(CASE WHEN EXISTS (
            SELECT 1
            FROM pt.pricing_version AS pv
            WHERE pv.case_id = pc.case_id AND pv.version_status = N'Approved'
        ) THEN 1 ELSE 0 END AS bit) AS has_approved_pricing_version,
        CAST((
            SELECT COUNT_BIG(*)
            FROM pt.draft_resource AS dr
            WHERE dr.draft_id = wd.draft_id AND dr.delivery_side = N'Onshore'
        ) AS bigint) AS onshore_resource_count,
        CAST((
            SELECT COUNT_BIG(*)
            FROM pt.draft_resource AS dr
            WHERE dr.draft_id = wd.draft_id AND dr.delivery_side = N'Offshore'
        ) AS bigint) AS offshore_resource_count,
        CAST((
            SELECT COUNT_BIG(*)
            FROM pt.draft_resource AS dr
            WHERE dr.draft_id = wd.draft_id
        ) AS bigint) AS total_resource_rows,
        CAST((
            SELECT COUNT_BIG(*)
            FROM pt.draft_additional_cost AS dac
            WHERE dac.draft_id = wd.draft_id
        ) AS bigint) AS additional_cost_row_count,
        CAST((
            SELECT COUNT_BIG(*)
            FROM pt.approval_request AS ar
            INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
            WHERE pv.case_id = pc.case_id AND ar.status = N'Pending'
        ) AS bigint) AS active_approval_request_count,
        CAST((
            SELECT COUNT_BIG(*)
            FROM pt.approval_request AS ar
            INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
            WHERE pv.case_id = pc.case_id AND ar.status = N'Illustrative'
        ) AS bigint) AS illustrative_approval_request_count,
        CAST((
            SELECT COUNT_BIG(*)
            FROM pt.approval_request AS ar
            INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
            WHERE pv.case_id = pc.case_id
              AND pv.version_number = 1
              AND ar.status = N'Illustrative'
              AND CHARINDEX(N'PROVISIONAL', CONVERT(nvarchar(max), ar.route_snapshot)) > 0
        ) AS bigint) AS illustrative_provisional_v1_count,
        CAST((
            SELECT COUNT_BIG(*)
            FROM pt.pricing_scenario AS ps
            WHERE ps.case_id = pc.case_id AND ps.deleted_at IS NULL
        ) AS bigint) AS scenario_count,
        CAST(CASE WHEN wd.saved_revision IS NOT NULL OR wd.saved_at IS NOT NULL THEN 1 ELSE 0 END AS bit) AS has_saved_calculation_metadata
    FROM @DemoInventory AS i
    INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = i.proposal_number AND pc.case_id = i.expected_case_id
    LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    LEFT JOIN sf ON sf.opp_id_norm = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
)
SELECT
    proposal_number,
    case_id,
    opportunity_id,
    salesforce_opportunity_type AS opportunity_type,
    inventory_scope,
    case_status,
    expected_case_status,
    draft_id,
    draft_status AS working_draft_status,
    working_draft_row_count,
    current_version_number,
    current_version_status,
    onshore_resource_count,
    offshore_resource_count,
    total_resource_rows,
    expected_resource_rows,
    additional_cost_row_count,
    expected_dac_rows,
    CASE WHEN has_saved_calculation_metadata = 1 THEN N'has_saved_metadata' ELSE N'none' END AS saved_calculation_status,
    draft_saved_revision AS saved_revision,
    scenario_count,
    historical_version_count,
    submitted_version_count,
    approved_version_count,
    has_approved_pricing_version,
    active_approval_request_count,
    illustrative_approval_request_count,
    illustrative_provisional_v1_count,
    v1_submitted_count,
    CASE
        WHEN case_id IS NULL THEN N'INVENTORY_CASE_ID_MISMATCH'
        WHEN case_status <> expected_case_status THEN N'INVENTORY_STATUS_MISMATCH'
        WHEN total_resource_rows <> expected_resource_rows THEN N'INVENTORY_RESOURCE_COUNT_MISMATCH'
        WHEN additional_cost_row_count <> expected_dac_rows THEN N'INVENTORY_DAC_COUNT_MISMATCH'
        WHEN inventory_scope = N'PROTECTED_APPROVED' THEN N'PROTECTED_DO_NOT_MODIFY'
        WHEN has_approved_pricing_version = 1 THEN N'INELIGIBLE_HAS_APPROVED_PRICING_VERSION'
        WHEN working_draft_row_count <> 1 THEN N'INELIGIBLE_WORKING_DRAFT_AMBIGUOUS'
        WHEN draft_status IS NULL OR draft_status <> N'Editable' THEN N'INELIGIBLE_WORKING_DRAFT_NOT_EDITABLE'
        WHEN active_approval_request_count > 0 THEN N'INELIGIBLE_ACTIVE_PENDING_APPROVAL'
        WHEN inventory_scope = N'CLEANUP_SUBMITTED'
             AND (
                v1_submitted_count <> 1
                OR historical_version_count <> 1
                OR illustrative_provisional_v1_count <> 1
                OR active_approval_request_count <> 0
                OR approved_version_count <> 0
             ) THEN N'INELIGIBLE_SUBMITTED_PATTERN_MISMATCH'
        WHEN inventory_scope IN (N'CLEANUP_DRAFT', N'CLEANUP_SUBMITTED') THEN N'WORKSPACE_CLEANUP_ELIGIBLE'
        ELSE N'INELIGIBLE_OUT_OF_SCOPE'
    END AS cleanup_eligibility,
    CASE
        WHEN inventory_scope = N'PROTECTED_APPROVED' THEN N'Approved demo — never modify working draft inputs'
        WHEN inventory_scope = N'CLEANUP_SUBMITTED' THEN N'Clears editable working draft only; V1 submitted snapshot + illustrative approval preserved'
        WHEN inventory_scope = N'CLEANUP_DRAFT' THEN N'Draft Editable — full working-draft input cleanup authorized'
        ELSE NULL
    END AS cleanup_eligibility_notes
FROM per_case
ORDER BY proposal_number;

PRINT N'=== Salesforce match (exactly one row per case) ===';
SELECT
    i.proposal_number,
    COUNT_BIG(sf.[Opportunity ID]) AS salesforce_match_rows
FROM @DemoInventory AS i
INNER JOIN pt.pricing_case AS pc ON pc.case_id = i.expected_case_id
LEFT JOIN [sandbox_project-track].dbo.salesforce_opportunities AS sf
    ON UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity ID]))), N''))
     = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
GROUP BY i.proposal_number
ORDER BY i.proposal_number;

PRINT N'=== HR dependency preflight (cleanup scope) ===';
SELECT
    i.proposal_number,
    COUNT_BIG(h.hr_cost_request_id) AS hr_requests_on_target_draft_resources
FROM @DemoInventory AS i
INNER JOIN pt.pricing_case AS pc ON pc.case_id = i.expected_case_id
INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
LEFT JOIN pt.draft_resource AS dr ON dr.draft_id = wd.draft_id
LEFT JOIN pt.hr_cost_request AS h ON h.draft_resource_id = dr.draft_resource_id
WHERE i.inventory_scope IN (N'CLEANUP_DRAFT', N'CLEANUP_SUBMITTED')
GROUP BY i.proposal_number
ORDER BY i.proposal_number;

PRINT N'=== Scenario draft-resource links (any scenario, including soft-deleted) ===';
SELECT
    i.proposal_number,
    COUNT_BIG(sr.scenario_resource_id) AS scenario_rows_linked_to_target_draft_resource
FROM @DemoInventory AS i
INNER JOIN pt.pricing_case AS pc ON pc.case_id = i.expected_case_id
INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
INNER JOIN pt.draft_resource AS dr ON dr.draft_id = wd.draft_id
INNER JOIN pt.scenario_resource AS sr ON sr.source_draft_resource_id = dr.draft_resource_id
WHERE i.inventory_scope IN (N'CLEANUP_DRAFT', N'CLEANUP_SUBMITTED')
GROUP BY i.proposal_number
ORDER BY i.proposal_number;

PRINT N'=== Scenario snapshot summary (preserved by apply; Apply Scenario may restore prefilled rows) ===';
SELECT
    i.proposal_number,
    ps.scenario_id,
    ps.scenario_name,
    ps.scenario_kind,
    ps.deleted_at,
    (SELECT COUNT_BIG(*) FROM pt.scenario_resource AS x WHERE x.scenario_id = ps.scenario_id) AS scenario_resource_rows,
    (SELECT COUNT_BIG(*) FROM pt.scenario_resource AS x WHERE x.scenario_id = ps.scenario_id AND x.source_draft_resource_id IS NOT NULL) AS scenario_rows_linked_to_draft
FROM @DemoInventory AS i
INNER JOIN pt.pricing_case AS pc ON pc.case_id = i.expected_case_id
INNER JOIN pt.pricing_scenario AS ps ON ps.case_id = pc.case_id
ORDER BY i.proposal_number, ps.deleted_at, ps.scenario_kind, ps.created_at;

PRINT N'=== Master cost coverage (96 rows, non-null cost_per_hour, no duplicates) ===';
SELECT COUNT_BIG(*) AS master_cost_row_count FROM pt.master_cost_rate;
SELECT COUNT(*) AS null_cost_per_hour FROM pt.master_cost_rate WHERE cost_per_hour IS NULL;
SELECT COUNT_BIG(*) AS duplicate_combination_groups
FROM (
    SELECT delivery_side, category_snapshot, role_ref, experience_snapshot
    FROM pt.master_cost_rate
    GROUP BY delivery_side, category_snapshot, role_ref, experience_snapshot
    HAVING COUNT(*) > 1
) AS d;

SELECT @@TRANCOUNT AS session_tran_count, XACT_STATE() AS xact_state;
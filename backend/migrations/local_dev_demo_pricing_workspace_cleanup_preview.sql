/*
  local_dev_demo_pricing_workspace_cleanup_preview.sql
  READ-ONLY — verified inventory targets, per-case delete counts, exclusion reasons.
  Expected aggregates: 11 cases, 25 draft_resource, 17 draft_additional_cost deletes.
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

DECLARE @ExpectedEligibleCaseCount int = 11;
DECLARE @ExpectedDraftResourceDeletes bigint = 25;
DECLARE @ExpectedDraftAdditionalCostDeletes bigint = 17;

;WITH joined AS (
    SELECT
        i.*,
        pc.case_id,
        pc.case_status AS actual_case_status,
        wd.draft_id,
        wd.draft_status,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.working_draft AS wd2 WHERE wd2.case_id = pc.case_id
        ) AS bigint) AS working_draft_row_count,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.draft_resource AS dr WHERE dr.draft_id = wd.draft_id
        ) AS bigint) AS actual_resource_rows,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.draft_additional_cost AS dac WHERE dac.draft_id = wd.draft_id
        ) AS bigint) AS actual_dac_rows,
        CAST(CASE WHEN EXISTS (
            SELECT 1 FROM pt.pricing_version AS pv
            WHERE pv.case_id = pc.case_id AND pv.version_status = N'Approved'
        ) THEN 1 ELSE 0 END AS bit) AS has_approved_pricing_version,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.approval_request AS ar
            INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
            WHERE pv.case_id = pc.case_id AND ar.status = N'Pending'
        ) AS bigint) AS active_approval_request_count,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.pricing_version AS pv
            WHERE pv.case_id = pc.case_id AND pv.version_number = 1 AND pv.version_status = N'Submitted'
        ) AS bigint) AS v1_submitted_count,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.pricing_version AS pv WHERE pv.case_id = pc.case_id
        ) AS bigint) AS historical_version_count,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.pricing_version AS pv
            WHERE pv.case_id = pc.case_id AND pv.version_status = N'Approved'
        ) AS bigint) AS approved_version_count,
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
            FROM pt.draft_resource AS dr
            INNER JOIN pt.hr_cost_request AS h ON h.draft_resource_id = dr.draft_resource_id
            WHERE dr.draft_id = wd.draft_id
        ) AS bigint) AS hr_request_count_on_draft_resources,
        CAST((
            SELECT COUNT_BIG(*)
            FROM pt.draft_resource AS dr
            INNER JOIN pt.scenario_resource AS sr ON sr.source_draft_resource_id = dr.draft_resource_id
            WHERE dr.draft_id = wd.draft_id
        ) AS bigint) AS scenario_links_to_draft_resources
    FROM @DemoInventory AS i
    LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = i.proposal_number AND pc.case_id = i.expected_case_id
    LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
),
flags AS (
    SELECT
        j.*,
        CASE
            WHEN j.case_id IS NULL THEN N'INVENTORY_CASE_ID_MISMATCH'
            WHEN j.actual_case_status <> j.expected_case_status THEN N'INVENTORY_STATUS_MISMATCH'
            WHEN j.actual_resource_rows <> j.expected_resource_rows THEN N'INVENTORY_RESOURCE_COUNT_MISMATCH'
            WHEN j.actual_dac_rows <> j.expected_dac_rows THEN N'INVENTORY_DAC_COUNT_MISMATCH'
            WHEN j.inventory_scope = N'PROTECTED_APPROVED' THEN N'PROTECTED_APPROVED'
            WHEN j.has_approved_pricing_version = 1 THEN N'BLOCKED_APPROVED_PRICING_VERSION'
            WHEN j.working_draft_row_count <> 1 THEN N'BLOCKED_WORKING_DRAFT_AMBIGUOUS'
            WHEN j.draft_status IS NULL OR j.draft_status <> N'Editable' THEN N'BLOCKED_NOT_EDITABLE'
            WHEN j.active_approval_request_count > 0 THEN N'BLOCKED_PENDING_APPROVAL'
            WHEN j.hr_request_count_on_draft_resources > 0 THEN N'BLOCKED_HR_DEPENDENCY'
            WHEN j.scenario_links_to_draft_resources > 0 THEN N'BLOCKED_SCENARIO_DRAFT_LINK'
            WHEN j.inventory_scope = N'CLEANUP_SUBMITTED'
                 AND (
                    j.v1_submitted_count <> 1
                    OR j.historical_version_count <> 1
                    OR j.illustrative_provisional_v1_count <> 1
                    OR j.approved_version_count <> 0
                 ) THEN N'BLOCKED_SUBMITTED_PATTERN'
            WHEN j.inventory_scope IN (N'CLEANUP_DRAFT', N'CLEANUP_SUBMITTED') THEN N'CLEANUP_ELIGIBLE'
            ELSE N'BLOCKED_UNKNOWN'
        END AS preview_action
    FROM joined AS j
)
SELECT
    proposal_number,
    case_id,
    inventory_scope,
    actual_case_status AS case_status,
    draft_id,
    draft_status,
    preview_action,
    CASE preview_action
        WHEN N'CLEANUP_ELIGIBLE' THEN NULL
        WHEN N'PROTECTED_APPROVED' THEN N'Never modify — Approved demo scope'
        WHEN N'INVENTORY_CASE_ID_MISMATCH' THEN N'Replace case / proposal mapping drift'
        WHEN N'INVENTORY_STATUS_MISMATCH' THEN N'Case status changed from verified inventory'
        WHEN N'INVENTORY_RESOURCE_COUNT_MISMATCH' THEN N'Resource row count drift — re-inspect before apply'
        WHEN N'INVENTORY_DAC_COUNT_MISMATCH' THEN N'Additional cost row count drift — re-inspect before apply'
        WHEN N'BLOCKED_APPROVED_PRICING_VERSION' THEN N'Approved pricing version on case — excluded'
        WHEN N'BLOCKED_PENDING_APPROVAL' THEN N'Pending approval active'
        WHEN N'BLOCKED_HR_DEPENDENCY' THEN N'HR cost request references draft resource'
        WHEN N'BLOCKED_SCENARIO_DRAFT_LINK' THEN N'Scenario snapshot linked to draft resource'
        WHEN N'BLOCKED_SUBMITTED_PATTERN' THEN N'Submitted workflow pattern no longer matches verified V1/illustrative contract'
        ELSE N'Review exclusion'
    END AS exclusion_reason,
    expected_resource_rows,
    actual_resource_rows,
    CASE WHEN preview_action = N'CLEANUP_ELIGIBLE' THEN actual_resource_rows ELSE 0 END AS draft_resource_rows_to_delete,
    expected_dac_rows,
    actual_dac_rows,
    CASE WHEN preview_action = N'CLEANUP_ELIGIBLE' THEN actual_dac_rows ELSE 0 END AS draft_additional_cost_rows_to_delete,
    CASE WHEN preview_action = N'CLEANUP_ELIGIBLE' THEN 1 ELSE 0 END AS will_reset_working_draft_saved_metadata
FROM flags
ORDER BY proposal_number;

PRINT N'=== Verified aggregate targets (must match apply defaults) ===';
SELECT
    @ExpectedEligibleCaseCount AS expected_eligible_case_count,
    @ExpectedDraftResourceDeletes AS expected_draft_resource_deletes,
    @ExpectedDraftAdditionalCostDeletes AS expected_draft_additional_cost_deletes;

SELECT
    SUM(CASE WHEN preview_action = N'CLEANUP_ELIGIBLE' THEN 1 ELSE 0 END) AS actual_eligible_case_count,
    SUM(CASE WHEN preview_action = N'CLEANUP_ELIGIBLE' THEN actual_resource_rows ELSE 0 END) AS actual_draft_resource_deletes,
    SUM(CASE WHEN preview_action = N'CLEANUP_ELIGIBLE' THEN actual_dac_rows ELSE 0 END) AS actual_draft_additional_cost_deletes,
    SUM(CASE WHEN preview_action = N'CLEANUP_ELIGIBLE' THEN 1 ELSE 0 END) AS actual_working_draft_metadata_resets,
    CASE
        WHEN SUM(CASE WHEN preview_action = N'CLEANUP_ELIGIBLE' THEN 1 ELSE 0 END) = @ExpectedEligibleCaseCount
         AND SUM(CASE WHEN preview_action = N'CLEANUP_ELIGIBLE' THEN actual_resource_rows ELSE 0 END) = @ExpectedDraftResourceDeletes
         AND SUM(CASE WHEN preview_action = N'CLEANUP_ELIGIBLE' THEN actual_dac_rows ELSE 0 END) = @ExpectedDraftAdditionalCostDeletes
            THEN N'AGGREGATE_MATCH_OK'
        ELSE N'AGGREGATE_MISMATCH_ABORT_APPLY'
    END AS aggregate_check
FROM flags;

PRINT N'=== Salesforce (read-only) ===';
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

SELECT @@TRANCOUNT AS session_tran_count, XACT_STATE() AS xact_state;
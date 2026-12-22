/*
  local_dev_renewal_submitted_utilization_preview.sql — READ-ONLY (PriceTrack_Dev).

  Submitted-scope apply: PT5A-2026-0012, 0015 only.
  Preserved (read-only): PT5A-2026-0003, 0006, 0009 must remain populated via local_dev_renewal_utilization_*.sql.

  Eligibility rules mirror local_dev_renewal_submitted_utilization_apply.sql and _verify.sql.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database — use PriceTrack_Dev' AS blocker;
    RETURN;
END;

IF @@TRANCOUNT > 0
BEGIN
    SELECT N'Open transaction detected — commit or rollback before preview' AS blocker, @@TRANCOUNT AS open_tran_count;
    RETURN;
END;

IF OBJECT_ID(N'pt.pricing_case', N'U') IS NULL
    THROW 59300, N'Missing pt.pricing_case', 1;

IF OBJECT_ID(N'pt.working_draft', N'U') IS NULL
    THROW 59301, N'Missing pt.working_draft', 1;

IF OBJECT_ID(N'[sandbox_project-track].dbo.salesforce_opportunities', N'U') IS NULL
BEGIN
    SELECT N'sandbox_project-track.dbo.salesforce_opportunities not visible' AS blocker;
    RETURN;
END;

PRINT N'=== Enabled triggers on pt.pricing_case (review before apply) ===';
SELECT
    t.name AS trigger_name,
    t.is_instead_of_trigger,
    t.is_disabled
FROM sys.triggers AS t
WHERE t.parent_id = OBJECT_ID(N'pt.pricing_case', N'U');

DECLARE @SubmittedUtilization TABLE (
    proposal_number nvarchar(64) NOT NULL PRIMARY KEY,
    prior_sow_weekly_hours decimal(18, 4) NOT NULL,
    actual_weekly_hours decimal(18, 4) NOT NULL
);

INSERT INTO @SubmittedUtilization (proposal_number, prior_sow_weekly_hours, actual_weekly_hours)
VALUES
    (N'PT5A-2026-0012', 320, 400),
    (N'PT5A-2026-0015', 200, 160);

DECLARE @SubmittedApplyScope TABLE (proposal_number nvarchar(64) NOT NULL PRIMARY KEY);
INSERT INTO @SubmittedApplyScope (proposal_number)
VALUES (N'PT5A-2026-0012'), (N'PT5A-2026-0015');

DECLARE @PreservedPopulated TABLE (
    proposal_number nvarchar(64) NOT NULL PRIMARY KEY,
    prior_sow_weekly_hours decimal(18, 4) NOT NULL,
    actual_weekly_hours decimal(18, 4) NOT NULL
);
INSERT INTO @PreservedPopulated (proposal_number, prior_sow_weekly_hours, actual_weekly_hours)
VALUES
    (N'PT5A-2026-0003', 320, 360),
    (N'PT5A-2026-0006', 240, 240),
    (N'PT5A-2026-0009', 400, 360);

PRINT N'=== Preserved Draft-scope utilization (must stay populated — not modified by submitted apply) ===';
SELECT
    pp.proposal_number,
    pc.prior_sow_weekly_hours,
    pc.actual_weekly_hours,
    CASE
        WHEN pc.case_id IS NULL THEN N'MISSING_CASE'
        WHEN pc.prior_sow_weekly_hours = pp.prior_sow_weekly_hours
         AND pc.actual_weekly_hours = pp.actual_weekly_hours
            THEN N'PRESERVED_POPULATED_OK'
        ELSE N'PRESERVED_MISMATCH_REVIEW'
    END AS preserved_status
FROM @PreservedPopulated AS pp
LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = pp.proposal_number
ORDER BY pp.proposal_number;

PRINT N'=== Submitted-scope proposal / Salesforce match counts (expect 1 / 1 each) ===';
SELECT
    d.proposal_number,
    COUNT_BIG(pc.case_id) AS pricing_case_rows,
    COUNT_BIG(sf.[Opportunity ID]) AS salesforce_match_rows
FROM @SubmittedUtilization AS d
LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = d.proposal_number
LEFT JOIN [sandbox_project-track].dbo.salesforce_opportunities AS sf
    ON pc.case_id IS NOT NULL
   AND UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity ID]))), N''))
    = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
GROUP BY d.proposal_number
ORDER BY d.proposal_number;

;WITH sf AS (
    SELECT
        UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), [Opportunity ID]))), N'')) AS opp_id_norm,
        [Opportunity Type] AS salesforce_opportunity_type
    FROM [sandbox_project-track].dbo.salesforce_opportunities
),
joined AS (
    SELECT
        d.proposal_number,
        pc.case_id,
        pc.opportunity_id,
        pc.case_status,
        wd.draft_status,
        wd.saved_at AS draft_saved_at,
        wd.saved_revision AS draft_saved_revision,
        CASE LOWER(LTRIM(RTRIM(sf.salesforce_opportunity_type)))
            WHEN N'renewal' THEN N'Renewal'
            WHEN N'existing renewal' THEN N'Renewal'
            ELSE N'UNMAPPED'
        END AS mapped_rate_card_type,
        pc.prior_sow_weekly_hours AS current_prior_sow_weekly_hours,
        pc.actual_weekly_hours AS current_actual_weekly_hours,
        pc.contract_end_date AS current_contract_end_date,
        d.prior_sow_weekly_hours AS proposed_prior_sow_weekly_hours,
        d.actual_weekly_hours AS proposed_actual_weekly_hours,
        CAST(CASE WHEN EXISTS (
            SELECT 1
            FROM pt.pricing_version AS pv
            WHERE pv.case_id = pc.case_id
              AND pv.version_number = 1
              AND pv.version_status = N'Submitted'
              AND pv.submitted_at IS NOT NULL
              AND pv.approved_at IS NULL
        ) THEN 1 ELSE 0 END AS bit) AS has_v1_submitted,
        CAST(CASE WHEN EXISTS (
            SELECT 1
            FROM pt.pricing_version AS pv
            WHERE pv.case_id = pc.case_id AND pv.version_status = N'Approved'
        ) THEN 1 ELSE 0 END AS bit) AS has_approved_version,
        CAST(CASE WHEN EXISTS (
            SELECT 1
            FROM pt.approval_request AS ar
            INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
            WHERE pv.case_id = pc.case_id AND ar.status = N'Pending'
        ) THEN 1 ELSE 0 END AS bit) AS has_pending_approval,
        CAST(CASE WHEN EXISTS (
            SELECT 1
            FROM pt.approval_request AS ar
            INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
            WHERE pv.case_id = pc.case_id
              AND pv.version_number = 1
              AND ar.status = N'Illustrative'
              AND CHARINDEX(N'PROVISIONAL', CONVERT(nvarchar(max), ar.route_snapshot)) > 0
        ) THEN 1 ELSE 0 END AS bit) AS has_v1_illustrative_provisional,
        CAST(CASE WHEN pc.case_id IS NULL THEN NULL
            ELSE (
                SELECT COUNT_BIG(*)
                FROM pt.working_draft AS wd2
                WHERE wd2.case_id = pc.case_id
            )
        END AS bigint) AS working_draft_rows,
        CAST(CASE WHEN pc.case_id IS NULL THEN NULL
            ELSE (
                SELECT COUNT_BIG(*)
                FROM pt.approval_request AS ar
                INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
                WHERE pv.case_id = pc.case_id
                  AND pv.version_number = 1
                  AND ar.status = N'Illustrative'
                  AND CHARINDEX(N'PROVISIONAL', CONVERT(nvarchar(max), ar.route_snapshot)) > 0
            )
        END AS bigint) AS illustrative_provisional_v1_count
    FROM @SubmittedUtilization AS d
    LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = d.proposal_number
    LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    LEFT JOIN sf
        ON sf.opp_id_norm = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
)
SELECT
    j.*,
    CASE
        WHEN j.case_id IS NULL THEN N'MISSING_OR_UNEXPECTED_TARGET'
        WHEN j.mapped_rate_card_type <> N'Renewal' THEN N'NOT_RENEWAL_CLASSIFIED'
        WHEN j.current_prior_sow_weekly_hours IS NOT NULL AND j.current_actual_weekly_hours IS NOT NULL
            THEN N'ALREADY_POPULATED_PRESERVED'
        WHEN (
            j.current_prior_sow_weekly_hours IS NULL
            AND j.current_actual_weekly_hours IS NOT NULL
        )
        OR (
            j.current_prior_sow_weekly_hours IS NOT NULL
            AND j.current_actual_weekly_hours IS NULL
        )
            THEN N'PARTIALLY_POPULATED_REVIEW_REQUIRED'
        WHEN j.case_status IS NULL OR j.case_status <> N'Submitted' THEN N'CASE_STATUS_NOT_SUBMITTED'
        WHEN j.draft_status IS NULL OR j.draft_status <> N'Editable' THEN N'WORKING_DRAFT_NOT_EDITABLE'
        WHEN j.draft_saved_at IS NOT NULL OR j.draft_saved_revision IS NOT NULL
            THEN N'WORKING_DRAFT_REVISION_UNEXPECTED'
        WHEN j.has_approved_version = 1 THEN N'APPROVED_VERSION_BLOCKING'
        WHEN j.has_pending_approval = 1 THEN N'PENDING_APPROVAL_BLOCKING'
        WHEN j.has_v1_submitted = 0 THEN N'HISTORICAL_V1_NOT_SUBMITTED'
        WHEN ISNULL(j.illustrative_provisional_v1_count, 0) <> 1 THEN N'ILLUSTRATIVE_APPROVAL_MISMATCH'
        WHEN ISNULL(j.working_draft_rows, 0) <> 1 THEN N'WORKING_DRAFT_AMBIGUOUS'
        WHEN sa.proposal_number IS NOT NULL
         AND j.case_status = N'Submitted'
         AND j.draft_status = N'Editable'
         AND j.mapped_rate_card_type = N'Renewal'
         AND j.current_prior_sow_weekly_hours IS NULL
         AND j.current_actual_weekly_hours IS NULL
         AND j.has_approved_version = 0
         AND j.has_pending_approval = 0
         AND j.has_v1_submitted = 1
         AND j.illustrative_provisional_v1_count = 1
         AND j.working_draft_rows = 1
            THEN N'SUBMITTED_APPLY_ELIGIBLE'
        WHEN sa.proposal_number IS NOT NULL THEN N'SUBMITTED_APPLY_INELIGIBLE'
        ELSE N'OUT_OF_SUBMITTED_APPLY_SCOPE'
    END AS preview_action
FROM joined AS j
LEFT JOIN @SubmittedApplyScope AS sa ON sa.proposal_number = j.proposal_number
ORDER BY j.proposal_number;

SELECT @@TRANCOUNT AS open_tran_count;

PRINT N'Synthetic utilization populates pt.pricing_case only — historical V1 financial snapshots unchanged.';
PRINT N'contract_end_date is NOT modified by submitted utilization apply.';
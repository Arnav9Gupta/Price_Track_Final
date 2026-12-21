/*
  local_dev_renewal_utilization_preview.sql — READ-ONLY (PriceTrack_Dev).

  Eligibility rules mirror local_dev_renewal_utilization_apply.sql and _verify.sql.
  Initial apply scope: PT5A-2026-0003, 0006, 0009 only.
  PT5A-2026-0012 and 0015 are intentionally excluded (Submitted scope).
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
    THROW 59100, N'Missing pt.pricing_case', 1;

IF OBJECT_ID(N'pt.working_draft', N'U') IS NULL
    THROW 59101, N'Missing pt.working_draft', 1;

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

DECLARE @DemoUtilization TABLE (
    proposal_number nvarchar(64) NOT NULL PRIMARY KEY,
    prior_sow_weekly_hours decimal(18, 4) NOT NULL,
    actual_weekly_hours decimal(18, 4) NOT NULL
);

INSERT INTO @DemoUtilization (proposal_number, prior_sow_weekly_hours, actual_weekly_hours)
VALUES
    (N'PT5A-2026-0003', 320, 360),
    (N'PT5A-2026-0006', 240, 240),
    (N'PT5A-2026-0009', 400, 360),
    (N'PT5A-2026-0012', 320, 400),
    (N'PT5A-2026-0015', 200, 160);

DECLARE @InitialApplyScope TABLE (proposal_number nvarchar(64) NOT NULL PRIMARY KEY);
INSERT INTO @InitialApplyScope (proposal_number)
VALUES (N'PT5A-2026-0003'), (N'PT5A-2026-0006'), (N'PT5A-2026-0009');

DECLARE @SubmittedExclusions TABLE (proposal_number nvarchar(64) NOT NULL PRIMARY KEY);
INSERT INTO @SubmittedExclusions (proposal_number)
VALUES (N'PT5A-2026-0012'), (N'PT5A-2026-0015');

PRINT N'=== Five-demo proposal / Salesforce match counts (expect 1 / 1 each) ===';
SELECT
    d.proposal_number,
    COUNT_BIG(pc.case_id) AS pricing_case_rows,
    COUNT_BIG(sf.[Opportunity ID]) AS salesforce_match_rows
FROM @DemoUtilization AS d
LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = d.proposal_number
LEFT JOIN [sandbox_project-track].dbo.salesforce_opportunities AS sf
    ON pc.case_id IS NOT NULL
   AND UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity ID]))), N''))
    = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
GROUP BY d.proposal_number
ORDER BY d.proposal_number;

PRINT N'=== Ambiguous Salesforce opportunity matches (five-demo scope) ===';
;WITH sf AS (
    SELECT
        UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), [Opportunity ID]))), N'')) AS opp_id_norm,
        CONVERT(nvarchar(4000), [Opportunity ID]) AS opportunity_id,
        [Opportunity Type] AS salesforce_opportunity_type,
        [Proposal Number] AS salesforce_proposal_number
    FROM [sandbox_project-track].dbo.salesforce_opportunities
),
scoped AS (
    SELECT
        d.proposal_number,
        pc.case_id,
        pc.opportunity_id,
        sf.opportunity_id AS sf_opportunity_id,
        sf.salesforce_opportunity_type,
        CASE LOWER(LTRIM(RTRIM(sf.salesforce_opportunity_type)))
            WHEN N'expansion' THEN N'New Business · Existing customer'
            WHEN N'existing expansion' THEN N'New Business · Existing customer'
            WHEN N'new business' THEN N'New Business · New customer'
            WHEN N'existing new business' THEN N'New Business · New customer'
            WHEN N'renewal' THEN N'Renewal'
            WHEN N'existing renewal' THEN N'Renewal'
            ELSE N'UNMAPPED'
        END AS mapped_rate_card_type,
        COUNT_BIG(*) OVER (PARTITION BY d.proposal_number) AS proposal_match_count,
        COUNT_BIG(*) OVER (
            PARTITION BY UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
        ) AS opportunity_match_count
    FROM @DemoUtilization AS d
    LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = d.proposal_number
    LEFT JOIN sf
        ON sf.opp_id_norm = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
)
SELECT *
FROM scoped
WHERE proposal_match_count <> 1
   OR opportunity_match_count > 1
   OR mapped_rate_card_type <> N'Renewal'
   OR sf_opportunity_id IS NULL;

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
            SELECT 1 FROM pt.pricing_version AS pv
            WHERE pv.case_id = pc.case_id AND pv.version_status IN (N'Submitted', N'Approved')
        ) THEN 1 ELSE 0 END AS bit) AS has_protected_version,
        CAST(CASE WHEN EXISTS (
            SELECT 1
            FROM pt.approval_request AS ar
            INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
            WHERE pv.case_id = pc.case_id AND ar.status = N'Pending'
        ) THEN 1 ELSE 0 END AS bit) AS has_pending_approval
    FROM @DemoUtilization AS d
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
        WHEN se.proposal_number IS NOT NULL THEN N'SUBMITTED_INTENTIONALLY_EXCLUDED'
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
        WHEN j.case_status IS NULL OR j.case_status <> N'Draft' THEN N'CASE_STATUS_NOT_DRAFT'
        WHEN j.draft_status IS NULL OR j.draft_status <> N'Editable' THEN N'WORKING_DRAFT_NOT_EDITABLE'
        WHEN j.has_protected_version = 1 THEN N'PROTECTED_VERSION_SUBMITTED_OR_APPROVED'
        WHEN j.has_pending_approval = 1 THEN N'PENDING_APPROVAL_BLOCKING'
        WHEN ia.proposal_number IS NOT NULL
         AND j.case_status = N'Draft'
         AND j.draft_status = N'Editable'
         AND j.mapped_rate_card_type = N'Renewal'
         AND j.current_prior_sow_weekly_hours IS NULL
         AND j.current_actual_weekly_hours IS NULL
         AND j.has_protected_version = 0
         AND j.has_pending_approval = 0
            THEN N'INITIAL_APPLY_ELIGIBLE'
        WHEN ia.proposal_number IS NOT NULL THEN N'INITIAL_APPLY_INELIGIBLE'
        ELSE N'OUT_OF_INITIAL_APPLY_SCOPE'
    END AS preview_action
FROM joined AS j
LEFT JOIN @InitialApplyScope AS ia ON ia.proposal_number = j.proposal_number
LEFT JOIN @SubmittedExclusions AS se ON se.proposal_number = j.proposal_number
ORDER BY j.proposal_number;

SELECT @@TRANCOUNT AS open_tran_count;

PRINT N'contract_end_date is NOT modified by utilization apply.';
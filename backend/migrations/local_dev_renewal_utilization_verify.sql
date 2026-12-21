/*
  local_dev_renewal_utilization_verify.sql — READ-ONLY post-apply checks (PriceTrack_Dev).

  Eligibility rules mirror local_dev_renewal_utilization_preview.sql and _apply.sql.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS blocker;
    RETURN;
END;

IF @@TRANCOUNT > 0
BEGIN
    SELECT N'Open transaction detected — commit or rollback before verify' AS blocker, @@TRANCOUNT AS open_tran_count;
    RETURN;
END;

DECLARE @Expected TABLE (
    proposal_number nvarchar(64) NOT NULL PRIMARY KEY,
    prior_sow_weekly_hours decimal(18, 4) NOT NULL,
    actual_weekly_hours decimal(18, 4) NOT NULL,
    initial_apply_scope bit NOT NULL
);

INSERT INTO @Expected (proposal_number, prior_sow_weekly_hours, actual_weekly_hours, initial_apply_scope)
VALUES
    (N'PT5A-2026-0003', 320, 360, 1),
    (N'PT5A-2026-0006', 240, 240, 1),
    (N'PT5A-2026-0009', 400, 360, 1),
    (N'PT5A-2026-0012', 320, 400, 0),
    (N'PT5A-2026-0015', 200, 160, 0);

DECLARE @SubmittedExclusions TABLE (proposal_number nvarchar(64) NOT NULL PRIMARY KEY);
INSERT INTO @SubmittedExclusions (proposal_number)
VALUES (N'PT5A-2026-0012'), (N'PT5A-2026-0015');

PRINT N'=== Five-demo proposal / Salesforce match counts (expect 1 / 1 each) ===';
SELECT
    e.proposal_number,
    COUNT_BIG(pc.case_id) AS pricing_case_rows,
    COUNT_BIG(sf.[Opportunity ID]) AS salesforce_match_rows
FROM @Expected AS e
LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = e.proposal_number
LEFT JOIN [sandbox_project-track].dbo.salesforce_opportunities AS sf
    ON pc.case_id IS NOT NULL
   AND UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity ID]))), N''))
    = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
GROUP BY e.proposal_number
ORDER BY e.proposal_number;

;WITH sf AS (
    SELECT
        UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), [Opportunity ID]))), N'')) AS opp_id_norm,
        [Opportunity Type] AS salesforce_opportunity_type
    FROM [sandbox_project-track].dbo.salesforce_opportunities
),
joined AS (
    SELECT
        e.proposal_number,
        e.prior_sow_weekly_hours AS expected_prior,
        e.actual_weekly_hours AS expected_actual,
        e.initial_apply_scope,
        pc.case_id,
        pc.case_status,
        wd.draft_status,
        pc.prior_sow_weekly_hours,
        pc.actual_weekly_hours,
        pc.contract_end_date,
        CASE LOWER(LTRIM(RTRIM(sf.salesforce_opportunity_type)))
            WHEN N'renewal' THEN N'Renewal'
            WHEN N'existing renewal' THEN N'Renewal'
            ELSE N'UNMAPPED'
        END AS mapped_rate_card_type,
        CAST(CASE WHEN EXISTS (
            SELECT 1 FROM pt.pricing_version AS pv
            WHERE pv.case_id = pc.case_id AND pv.version_status IN (N'Submitted', N'Approved')
        ) THEN 1 ELSE 0 END AS bit) AS has_protected_version
    FROM @Expected AS e
    LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = e.proposal_number
    LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    LEFT JOIN sf
        ON sf.opp_id_norm = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
)
SELECT
    j.proposal_number,
    j.prior_sow_weekly_hours,
    j.actual_weekly_hours,
    j.expected_prior,
    j.expected_actual,
    j.case_status,
    j.draft_status,
    j.mapped_rate_card_type,
    j.contract_end_date,
    CASE
        WHEN j.case_id IS NULL THEN N'MISSING_OR_UNEXPECTED_TARGET'
        WHEN j.mapped_rate_card_type <> N'Renewal' THEN N'NOT_RENEWAL_CLASSIFIED'
        WHEN se.proposal_number IS NOT NULL
         AND j.prior_sow_weekly_hours IS NULL
         AND j.actual_weekly_hours IS NULL
            THEN N'SUBMITTED_INTENTIONALLY_EXCLUDED'
        WHEN se.proposal_number IS NOT NULL THEN N'SUBMITTED_EXCLUSION_UTILIZATION_NOT_NULL'
        WHEN j.prior_sow_weekly_hours = j.expected_prior AND j.actual_weekly_hours = j.expected_actual
            THEN N'SUCCESSFULLY_POPULATED'
        WHEN j.prior_sow_weekly_hours IS NOT NULL AND j.actual_weekly_hours IS NOT NULL
            AND (j.prior_sow_weekly_hours <> j.expected_prior OR j.actual_weekly_hours <> j.expected_actual)
            THEN N'MISMATCH'
        WHEN (
            j.prior_sow_weekly_hours IS NULL
            AND j.actual_weekly_hours IS NOT NULL
        )
        OR (
            j.prior_sow_weekly_hours IS NOT NULL
            AND j.actual_weekly_hours IS NULL
        )
            THEN N'PARTIALLY_POPULATED_REVIEW_REQUIRED'
        WHEN j.prior_sow_weekly_hours IS NOT NULL OR j.actual_weekly_hours IS NOT NULL
            THEN N'ALREADY_POPULATED_PRESERVED'
        WHEN j.case_status IS NULL OR j.case_status <> N'Draft' THEN N'CASE_STATUS_NOT_DRAFT'
        WHEN j.draft_status IS NULL OR j.draft_status <> N'Editable' THEN N'WORKING_DRAFT_NOT_EDITABLE'
        WHEN j.initial_apply_scope = 1
         AND j.case_status = N'Draft'
         AND j.draft_status = N'Editable'
         AND j.has_protected_version = 0
            THEN N'PENDING_INITIAL_APPLY'
        WHEN j.initial_apply_scope = 1 THEN N'INITIAL_APPLY_INELIGIBLE'
        ELSE N'OUT_OF_INITIAL_SCOPE'
    END AS verify_status
FROM joined AS j
LEFT JOIN @SubmittedExclusions AS se ON se.proposal_number = j.proposal_number
ORDER BY j.proposal_number;

SELECT @@TRANCOUNT AS open_tran_count;
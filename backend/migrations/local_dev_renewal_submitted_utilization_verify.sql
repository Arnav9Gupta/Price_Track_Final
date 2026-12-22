/*
  local_dev_renewal_submitted_utilization_verify.sql — READ-ONLY post-apply checks (PriceTrack_Dev).

  Verifies submitted-scope synthetic utilization (0012, 0015) and preserved Draft-scope rows (0003, 0006, 0009).
  Eligibility rules mirror local_dev_renewal_submitted_utilization_preview.sql and _apply.sql.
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
    submitted_apply_scope bit NOT NULL
);

INSERT INTO @Expected (proposal_number, prior_sow_weekly_hours, actual_weekly_hours, submitted_apply_scope)
VALUES
    (N'PT5A-2026-0003', 320, 360, 0),
    (N'PT5A-2026-0006', 240, 240, 0),
    (N'PT5A-2026-0009', 400, 360, 0),
    (N'PT5A-2026-0012', 320, 400, 1),
    (N'PT5A-2026-0015', 200, 160, 1);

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
        e.submitted_apply_scope,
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
            SELECT 1
            FROM pt.pricing_version AS pv
            WHERE pv.case_id = pc.case_id
              AND pv.version_number = 1
              AND pv.version_status = N'Submitted'
        ) THEN 1 ELSE 0 END AS bit) AS has_v1_submitted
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
    j.has_v1_submitted,
    CASE
        WHEN j.case_id IS NULL THEN N'MISSING_OR_UNEXPECTED_TARGET'
        WHEN j.mapped_rate_card_type <> N'Renewal' THEN N'NOT_RENEWAL_CLASSIFIED'
        WHEN j.submitted_apply_scope = 1
         AND j.prior_sow_weekly_hours = j.expected_prior
         AND j.actual_weekly_hours = j.expected_actual
            THEN N'SYNTHETIC_DEV_POPULATED'
        WHEN j.submitted_apply_scope = 0
         AND j.prior_sow_weekly_hours = j.expected_prior
         AND j.actual_weekly_hours = j.expected_actual
            THEN N'PRESERVED_DRAFT_SCOPE_POPULATED'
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
        WHEN j.submitted_apply_scope = 1
         AND j.prior_sow_weekly_hours IS NULL
         AND j.actual_weekly_hours IS NULL
         AND j.case_status = N'Submitted'
         AND j.draft_status = N'Editable'
         AND j.has_v1_submitted = 1
            THEN N'PENDING_SUBMITTED_APPLY'
        WHEN j.submitted_apply_scope = 0
         AND j.prior_sow_weekly_hours IS NULL
         AND j.actual_weekly_hours IS NULL
            THEN N'PRESERVED_ROW_MISSING_UTILIZATION'
        WHEN j.prior_sow_weekly_hours IS NOT NULL OR j.actual_weekly_hours IS NOT NULL
            THEN N'ALREADY_POPULATED_REVIEW'
        ELSE N'OUT_OF_SCOPE'
    END AS verify_status
FROM joined AS j
ORDER BY j.proposal_number;

SELECT @@TRANCOUNT AS open_tran_count;
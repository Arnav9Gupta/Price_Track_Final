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
        END AS bigint) AS illustrative_provisional_v1_count,
        wd.saved_at AS draft_saved_at,
        wd.saved_revision AS draft_saved_revision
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
    j.has_approved_version,
    j.has_pending_approval,
    j.working_draft_rows,
    j.illustrative_provisional_v1_count,
    j.draft_saved_at,
    j.draft_saved_revision,
    CASE
        WHEN j.case_id IS NULL THEN N'MISSING_OR_UNEXPECTED_TARGET'
        WHEN j.mapped_rate_card_type <> N'Renewal' THEN N'NOT_RENEWAL_CLASSIFIED'
        WHEN j.submitted_apply_scope = 1 AND j.working_draft_rows <> 1 THEN N'WORKING_DRAFT_AMBIGUOUS'
        WHEN j.submitted_apply_scope = 1 AND j.case_status <> N'Submitted' THEN N'CASE_STATUS_NOT_SUBMITTED'
        WHEN j.submitted_apply_scope = 1 AND (j.draft_status IS NULL OR j.draft_status <> N'Editable')
            THEN N'WORKING_DRAFT_NOT_EDITABLE'
        WHEN j.submitted_apply_scope = 1
         AND (j.draft_saved_at IS NOT NULL OR j.draft_saved_revision IS NOT NULL)
            THEN N'WORKING_DRAFT_REVISION_UNEXPECTED'
        WHEN j.submitted_apply_scope = 1 AND j.has_approved_version = 1 THEN N'APPROVED_VERSION_UNEXPECTED'
        WHEN j.submitted_apply_scope = 1 AND j.has_pending_approval = 1 THEN N'PENDING_APPROVAL_UNEXPECTED'
        WHEN j.submitted_apply_scope = 1 AND j.has_v1_submitted = 0 THEN N'HISTORICAL_V1_NOT_SUBMITTED'
        WHEN j.submitted_apply_scope = 1 AND ISNULL(j.illustrative_provisional_v1_count, 0) <> 1
            THEN N'ILLUSTRATIVE_APPROVAL_MISMATCH'
        WHEN j.submitted_apply_scope = 1
         AND j.prior_sow_weekly_hours = j.expected_prior
         AND j.actual_weekly_hours = j.expected_actual
         AND j.case_status = N'Submitted'
         AND j.draft_status = N'Editable'
         AND j.has_v1_submitted = 1
         AND j.illustrative_provisional_v1_count = 1
         AND j.has_approved_version = 0
         AND j.has_pending_approval = 0
         AND j.draft_saved_at IS NULL
         AND j.draft_saved_revision IS NULL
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
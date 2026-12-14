/*
  local_dev_draft_resource_usd_rate_currency_preview.sql
  READ-ONLY — PriceTrack_Dev only.

  Identifies working-draft resources with effective USD-style hourly rates but NULL rate_currency.
  Targets the four SSMS-confirmed rows (Opportunity 01 ×3, Opportunity 07 ×1) plus any similar rows.

  Review output before running local_dev_draft_resource_usd_rate_currency_apply.sql.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

DECLARE @UsdDraftCurrency char(3) = N'USD';

;WITH candidate AS (
    SELECT
        pc.case_id,
        pc.opportunity_id,
        pc.case_display_id,
        pc.proposal_number,
        wd.draft_id,
        wd.currency_code AS draft_currency_code,
        r.draft_resource_id,
        r.delivery_side,
        r.role_ref,
        r.experience_snapshot,
        r.effective_cost_rate,
        r.effective_price_rate,
        r.rate_currency,
        r.rate_source_ref,
        r.original_cost_rate,
        r.original_price_rate,
        r.location_type
    FROM pt.pricing_case AS pc
    INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    INNER JOIN pt.draft_resource AS r ON r.draft_id = wd.draft_id
    WHERE r.rate_currency IS NULL
      AND (r.effective_cost_rate IS NOT NULL OR r.effective_price_rate IS NOT NULL)
      AND UPPER(LTRIM(RTRIM(ISNULL(wd.currency_code, N'USD')))) = @UsdDraftCurrency
)
SELECT
    N'candidate_null_rate_currency_usd_draft' AS row_kind,
    c.*
FROM candidate AS c
ORDER BY c.opportunity_id, c.role_ref, c.effective_cost_rate;

SELECT
    N'summary' AS row_kind,
    COUNT_BIG(*) AS candidate_count,
    SUM(CASE WHEN role_ref = N'Lead Analyst' AND effective_cost_rate = 66 AND effective_price_rate = 128.70 THEN 1 ELSE 0 END)
        AS opp01_lead_analyst_match,
    SUM(CASE WHEN role_ref = N'Analyst' AND effective_cost_rate = 74 AND effective_price_rate = 144.30 THEN 1 ELSE 0 END)
        AS opp01_analyst_match,
    SUM(CASE WHEN role_ref = N'Senior Analyst' AND effective_cost_rate = 57 AND effective_price_rate = 111.15 THEN 1 ELSE 0 END)
        AS opp01_senior_analyst_match,
    SUM(CASE WHEN role_ref = N'Senior Analyst' AND effective_cost_rate = 69 AND effective_price_rate = 134.55 THEN 1 ELSE 0 END)
        AS opp07_senior_analyst_match
FROM candidate;

SELECT
    N'excluded_non_usd_draft_currency' AS row_kind,
    COUNT_BIG(*) AS row_count
FROM pt.draft_resource AS r
INNER JOIN pt.working_draft AS wd ON wd.draft_id = r.draft_id
WHERE r.rate_currency IS NULL
  AND (r.effective_cost_rate IS NOT NULL OR r.effective_price_rate IS NOT NULL)
  AND UPPER(LTRIM(RTRIM(ISNULL(wd.currency_code, N'')))) NOT IN (N'', @UsdDraftCurrency);

GO
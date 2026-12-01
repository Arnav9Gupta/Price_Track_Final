/*
  local_dev_financial_scenario_diagnostics.sql
  READ-ONLY — PriceTrack_Dev only.

  Financial calculation + What-If Simulator readiness for all pricing cases.
  Run in SSMS 22; share full result sets with the development agent.
  Cursor does not execute this script.

  Verified column contracts (PriceTrack_Dev, SSMS 22):
    pt.cola_rule — region_ref, configured_by, created_at (no updated_at)
    pt.version_cola — region_snapshot, rule_effective_from, cola_rule_id, renewal_source_ref (no region_ref, no captured_at)
    pt.pricing_version — captured_at, submitted_at, approved_at (version-level capture timestamps)
    pt.scenario_result — calculated_at (scenario financial snapshot time)
    pt.working_draft — updated_at, saved_at
    pt.master_cost_rate — updated_at, updated_by
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

IF OBJECT_ID(N'pt.pricing_case', N'U') IS NULL
BEGIN
    THROW 59610, N'Expected pt.pricing_case', 1;
END;

PRINT N'=== 1. Pricing cases (expect 15) ===';
SELECT
    pc.case_id,
    pc.opportunity_id,
    pc.proposal_number,
    pc.case_status,
    pc.created_at
FROM pt.pricing_case AS pc
ORDER BY pc.created_at, pc.case_id;

SELECT COUNT_BIG(*) AS pricing_case_count FROM pt.pricing_case;

PRINT N'=== 2. Working draft status and calculation assumptions ===';
SELECT
    pc.case_id,
    wd.draft_id,
    wd.draft_status,
    wd.hours_per_month,
    wd.bench_loading_pct,
    wd.discount_pct,
    wd.currency_code,
    wd.calculation_revision,
    wd.saved_revision,
    wd.saved_at,
    wd.saved_by,
    wd.applied_scenario_id,
    wd.updated_at
FROM pt.pricing_case AS pc
LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
ORDER BY pc.created_at, pc.case_id;

PRINT N'=== 3. Onshore / Offshore resource counts per case ===';
SELECT
    pc.case_id,
    wd.draft_id,
    wd.draft_status,
    COUNT_BIG(r.draft_resource_id) AS resource_rows,
    SUM(CASE WHEN LOWER(LTRIM(RTRIM(r.delivery_side))) = N'onshore' THEN 1 ELSE 0 END) AS onshore_rows,
    SUM(CASE WHEN LOWER(LTRIM(RTRIM(r.delivery_side))) = N'offshore' THEN 1 ELSE 0 END) AS offshore_rows
FROM pt.pricing_case AS pc
LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
LEFT JOIN pt.draft_resource AS r ON r.draft_id = wd.draft_id
GROUP BY pc.case_id, wd.draft_id, wd.draft_status
ORDER BY resource_rows DESC, pc.case_id;

PRINT N'=== 4. Missing category, role, experience, or rates (per resource row) ===';
SELECT
    pc.case_id,
    r.draft_resource_id,
    r.delivery_side,
    r.category_snapshot,
    r.role_ref,
    r.experience_snapshot,
    r.people,
    r.months,
    r.billability_pct,
    r.unused_capacity_covered,
    r.effective_cost_rate,
    r.effective_price_rate,
    r.original_cost_rate,
    r.original_price_rate,
    r.rate_currency,
    r.rate_source_ref,
    CASE
        WHEN r.category_snapshot IS NULL OR LTRIM(RTRIM(r.category_snapshot)) = N'' THEN 1
        ELSE 0
    END AS missing_category,
    CASE WHEN r.role_ref IS NULL OR LTRIM(RTRIM(r.role_ref)) = N'' THEN 1 ELSE 0 END AS missing_role,
    CASE
        WHEN r.experience_snapshot IS NULL OR LTRIM(RTRIM(r.experience_snapshot)) = N'' THEN 1
        ELSE 0
    END AS missing_experience,
    CASE WHEN r.effective_cost_rate IS NULL THEN 1 ELSE 0 END AS missing_cost_rate,
    CASE WHEN r.effective_price_rate IS NULL THEN 1 ELSE 0 END AS missing_price_rate,
    CASE WHEN r.rate_currency IS NULL OR LTRIM(RTRIM(r.rate_currency)) <> N'USD' THEN 1 ELSE 0 END AS non_usd_or_missing_currency
FROM pt.pricing_case AS pc
INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
INNER JOIN pt.draft_resource AS r ON r.draft_id = wd.draft_id
WHERE
    r.category_snapshot IS NULL OR LTRIM(RTRIM(r.category_snapshot)) = N''
    OR r.role_ref IS NULL OR LTRIM(RTRIM(r.role_ref)) = N''
    OR r.experience_snapshot IS NULL OR LTRIM(RTRIM(r.experience_snapshot)) = N''
    OR r.effective_cost_rate IS NULL
    OR r.effective_price_rate IS NULL
    OR r.rate_currency IS NULL OR LTRIM(RTRIM(r.rate_currency)) <> N'USD'
ORDER BY pc.case_id, r.delivery_side, r.draft_resource_id;

PRINT N'=== 5. Billability and unused-capacity summary per case ===';
SELECT
    pc.case_id,
    COUNT_BIG(r.draft_resource_id) AS rows,
    SUM(CASE WHEN r.billability_pct IS NULL THEN 1 ELSE 0 END) AS missing_billability,
    MIN(r.billability_pct) AS min_billability_frac,
    MAX(r.billability_pct) AS max_billability_frac,
    SUM(CASE WHEN r.unused_capacity_covered IS NULL THEN 1 ELSE 0 END) AS missing_unused_coverage,
    SUM(CASE WHEN r.unused_capacity_covered = 1 THEN 1 ELSE 0 END) AS covered_yes_rows,
    SUM(CASE WHEN r.unused_capacity_covered = 0 THEN 1 ELSE 0 END) AS covered_no_rows
FROM pt.pricing_case AS pc
INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
INNER JOIN pt.draft_resource AS r ON r.draft_id = wd.draft_id
GROUP BY pc.case_id
ORDER BY pc.case_id;

PRINT N'=== 6. Saved Additional Costs (PT5B_1–PT5B_4) per case ===';
IF OBJECT_ID(N'pt.additional_cost_type', N'U') IS NOT NULL
   AND OBJECT_ID(N'pt.draft_additional_cost', N'U') IS NOT NULL
BEGIN
    SELECT
        pc.case_id,
        t.cost_code,
        t.cost_item_name,
        dac.committed_quantity,
        dac.committed_unit_cost,
        dac.committed_months,
        dac.committed_total_cost,
        dac.saved_at,
        dac.saved_by
    FROM pt.pricing_case AS pc
    INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    CROSS JOIN pt.additional_cost_type AS t
    LEFT JOIN pt.draft_additional_cost AS dac
        ON dac.draft_id = wd.draft_id AND dac.cost_type_id = t.cost_type_id
    WHERE t.active = 1 AND t.cost_code IN (N'PT5B_1', N'PT5B_2', N'PT5B_3', N'PT5B_4')
    ORDER BY pc.case_id, t.display_order;

    SELECT
        pc.case_id,
        SUM(CASE WHEN dac.saved_at IS NOT NULL AND dac.committed_total_cost IS NOT NULL THEN 1 ELSE 0 END) AS saved_cost_lines,
        SUM(CASE WHEN dac.saved_at IS NOT NULL THEN dac.committed_total_cost ELSE 0 END) AS saved_additional_total
    FROM pt.pricing_case AS pc
    INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    LEFT JOIN pt.draft_additional_cost AS dac ON dac.draft_id = wd.draft_id
    LEFT JOIN pt.additional_cost_type AS t ON t.cost_type_id = dac.cost_type_id
        AND t.cost_code IN (N'PT5B_1', N'PT5B_2', N'PT5B_3', N'PT5B_4')
    GROUP BY pc.case_id
    ORDER BY pc.case_id;
END
ELSE
    SELECT N'draft_additional_cost tables not present' AS note;

PRINT N'=== 7. Bench-loading assumption vs Step 6E fixed 5% ===';
SELECT
    pc.case_id,
    wd.bench_loading_pct,
    CASE
        WHEN wd.bench_loading_pct IS NULL THEN N'missing'
        WHEN ABS(CAST(wd.bench_loading_pct AS FLOAT) - 0.05) < 0.0001 THEN N'matches_5pct'
        ELSE N'differs_from_5pct'
    END AS bench_loading_check
FROM pt.pricing_case AS pc
LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
ORDER BY pc.case_id;

PRINT N'=== 8. Pricing Master (pt.master_cost_rate) coverage ===';
IF OBJECT_ID(N'pt.master_cost_rate', N'U') IS NOT NULL
BEGIN
    SELECT COUNT_BIG(*) AS master_cost_rate_rows FROM pt.master_cost_rate;

    SELECT
        pc.case_id,
        r.draft_resource_id,
        r.delivery_side,
        r.category_snapshot,
        r.role_ref,
        r.experience_snapshot,
        m.cost_per_hour AS master_cost_per_hour,
        m.master_cost_rate_id
    FROM pt.pricing_case AS pc
    INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    INNER JOIN pt.draft_resource AS r ON r.draft_id = wd.draft_id
    LEFT JOIN pt.master_cost_rate AS m
        ON LOWER(LTRIM(RTRIM(m.delivery_side))) = LOWER(LTRIM(RTRIM(r.delivery_side)))
        AND LTRIM(RTRIM(m.category_snapshot)) = LTRIM(RTRIM(r.category_snapshot))
        AND LTRIM(RTRIM(m.role_ref)) = LTRIM(RTRIM(r.role_ref))
        AND REPLACE(LTRIM(RTRIM(m.experience_snapshot)), NCHAR(8211), N'-')
            = REPLACE(LTRIM(RTRIM(r.experience_snapshot)), NCHAR(8211), N'-')
    WHERE r.effective_cost_rate IS NULL
    ORDER BY pc.case_id, r.draft_resource_id;

    SELECT
        N'draft rows with no master match' AS metric,
        COUNT_BIG(*) AS row_count
    FROM pt.pricing_case AS pc
    INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    INNER JOIN pt.draft_resource AS r ON r.draft_id = wd.draft_id
    LEFT JOIN pt.master_cost_rate AS m
        ON LOWER(LTRIM(RTRIM(m.delivery_side))) = LOWER(LTRIM(RTRIM(r.delivery_side)))
        AND LTRIM(RTRIM(m.category_snapshot)) = LTRIM(RTRIM(r.category_snapshot))
        AND LTRIM(RTRIM(m.role_ref)) = LTRIM(RTRIM(r.role_ref))
        AND REPLACE(LTRIM(RTRIM(m.experience_snapshot)), NCHAR(8211), N'-')
            = REPLACE(LTRIM(RTRIM(r.experience_snapshot)), NCHAR(8211), N'-')
    WHERE m.master_cost_rate_id IS NULL;
END
ELSE
    SELECT N'pt.master_cost_rate not present' AS note;

PRINT N'=== 9. Pricing scenarios per case ===';
IF OBJECT_ID(N'pt.pricing_scenario', N'U') IS NOT NULL
BEGIN
    SELECT
        pc.case_id,
        ps.scenario_id,
        ps.scenario_name,
        ps.scenario_kind,
        ps.input_fingerprint,
        ps.captured_draft_revision,
        ps.snapshot_contract_version,
        ps.created_by,
        ps.created_at,
        ps.deleted_at
    FROM pt.pricing_case AS pc
    LEFT JOIN pt.pricing_scenario AS ps ON ps.case_id = pc.case_id AND ps.deleted_at IS NULL
    ORDER BY pc.case_id, ps.created_at, ps.scenario_id;

    SELECT
        pc.case_id,
        COUNT_BIG(ps.scenario_id) AS active_scenario_count,
        SUM(CASE WHEN ps.scenario_kind = N'Base' THEN 1 ELSE 0 END) AS base_scenario_count,
        SUM(CASE WHEN ps.scenario_kind = N'Saved' THEN 1 ELSE 0 END) AS saved_scenario_count
    FROM pt.pricing_case AS pc
    LEFT JOIN pt.pricing_scenario AS ps ON ps.case_id = pc.case_id AND ps.deleted_at IS NULL
    GROUP BY pc.case_id
    ORDER BY pc.case_id;
END
ELSE
    SELECT N'pt.pricing_scenario not present' AS note;

PRINT N'=== 10. Scenario resource snapshots ===';
IF OBJECT_ID(N'pt.scenario_resource', N'U') IS NOT NULL
   AND OBJECT_ID(N'pt.pricing_scenario', N'U') IS NOT NULL
BEGIN
    SELECT
        pc.case_id,
        ps.scenario_id,
        ps.scenario_name,
        ps.scenario_kind,
        COUNT_BIG(sr.scenario_resource_id) AS scenario_resource_rows,
        SUM(CASE WHEN sr.cost_rate IS NULL OR sr.price_rate IS NULL THEN 1 ELSE 0 END) AS missing_scenario_rates
    FROM pt.pricing_case AS pc
    INNER JOIN pt.pricing_scenario AS ps ON ps.case_id = pc.case_id AND ps.deleted_at IS NULL
    LEFT JOIN pt.scenario_resource AS sr ON sr.scenario_id = ps.scenario_id
    GROUP BY pc.case_id, ps.scenario_id, ps.scenario_name, ps.scenario_kind
    ORDER BY pc.case_id, ps.scenario_id;
END
ELSE
    SELECT N'scenario_resource or pricing_scenario not present' AS note;

PRINT N'=== 11. Scenario financial assumptions (scenario_result) ===';
IF OBJECT_ID(N'pt.scenario_result', N'U') IS NOT NULL
   AND OBJECT_ID(N'pt.pricing_scenario', N'U') IS NOT NULL
BEGIN
    SELECT
        pc.case_id,
        ps.scenario_id,
        ps.scenario_name,
        sr.hours_per_month,
        sr.bench_loading_pct,
        sr.discount_pct,
        sr.currency_code,
        sr.calculation_revision,
        sr.calculated_at
    FROM pt.pricing_case AS pc
    INNER JOIN pt.pricing_scenario AS ps ON ps.case_id = pc.case_id AND ps.deleted_at IS NULL
    LEFT JOIN pt.scenario_result AS sr ON sr.scenario_id = ps.scenario_id
    ORDER BY pc.case_id, ps.scenario_id;
END
ELSE
    SELECT N'scenario_result or pricing_scenario not present' AS note;

PRINT N'=== 12. Cases with applied scenario on working draft ===';
IF OBJECT_ID(N'pt.pricing_scenario', N'U') IS NOT NULL
BEGIN
    SELECT
        pc.case_id,
        wd.draft_id,
        wd.applied_scenario_id,
        ps.scenario_name,
        ps.scenario_kind
    FROM pt.pricing_case AS pc
    INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    LEFT JOIN pt.pricing_scenario AS ps ON ps.scenario_id = wd.applied_scenario_id
    ORDER BY pc.case_id;
END
ELSE
    SELECT N'pricing_scenario not present' AS note;

PRINT N'=== 13. Regional COLA master (pt.cola_rule) ===';
IF OBJECT_ID(N'pt.cola_rule', N'U') IS NOT NULL
BEGIN
    /* Verified PriceTrack_Dev: no updated_at — use created_at, configured_by */
    SELECT
        cr.cola_rule_id,
        cr.region_ref,
        cr.cola_pct,
        CAST(cr.cola_pct AS FLOAT) * 100 AS display_pct,
        cr.effective_from,
        cr.effective_to,
        cr.rule_version,
        cr.configured_by,
        cr.created_at
    FROM pt.cola_rule AS cr
    ORDER BY cr.region_ref, cr.effective_from DESC;
END
ELSE
    SELECT N'pt.cola_rule not present' AS note;

PRINT N'=== 14. Version COLA snapshots (renewal history) ===';
IF OBJECT_ID(N'pt.version_cola', N'U') IS NOT NULL AND OBJECT_ID(N'pt.pricing_version', N'U') IS NOT NULL
BEGIN
    /*
      Historical COLA: region_snapshot on pt.version_cola (not region_ref).
      Version capture time: pt.pricing_version.captured_at (not on version_cola).
    */
    SELECT
        pc.case_id,
        pv.version_id,
        pv.version_number,
        pv.version_status,
        pv.captured_at AS version_captured_at,
        pv.submitted_at,
        pv.approved_at,
        vc.version_cola_id,
        vc.region_snapshot,
        vc.cola_pct,
        CAST(vc.cola_pct AS FLOAT) * 100 AS display_pct,
        vc.rule_effective_from,
        vc.cola_rule_id,
        vc.renewal_source_ref
    FROM pt.pricing_case AS pc
    INNER JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id
    LEFT JOIN pt.version_cola AS vc ON vc.version_id = pv.version_id
    ORDER BY pc.case_id, pv.version_number, vc.region_snapshot;
END
ELSE
    SELECT N'version_cola or pricing_version not present' AS note;

PRINT N'=== 15. Opportunity type (Salesforce) for Renewal vs New Business ===';
IF OBJECT_ID(N'dbo.salesforce_opportunities', N'U') IS NOT NULL
BEGIN
    SELECT
        pc.case_id,
        o.[Opportunity Type] AS opportunity_type,
        o.[Region] AS region,
        o.[Opportunity Name] AS opportunity_name
    FROM pt.pricing_case AS pc
    LEFT JOIN dbo.salesforce_opportunities AS o ON o.[Opportunity ID] = pc.opportunity_id
    ORDER BY pc.case_id;
END;

PRINT N'=== 16. Missing calculation inputs — case rollup ===';
IF OBJECT_ID(N'pt.pricing_scenario', N'U') IS NOT NULL
BEGIN
    ;WITH draft AS (
        SELECT
            pc.case_id,
            wd.draft_id,
            wd.draft_status,
            wd.hours_per_month,
            wd.bench_loading_pct
        FROM pt.pricing_case AS pc
        LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    ),
    res AS (
        SELECT
            wd.case_id,
            COUNT_BIG(r.draft_resource_id) AS resource_rows,
            SUM(CASE WHEN r.effective_cost_rate IS NULL OR r.effective_price_rate IS NULL THEN 1 ELSE 0 END) AS rows_missing_rates,
            SUM(CASE WHEN r.unused_capacity_covered IS NULL THEN 1 ELSE 0 END) AS rows_missing_unused
        FROM pt.working_draft AS wd
        LEFT JOIN pt.draft_resource AS r ON r.draft_id = wd.draft_id
        GROUP BY wd.case_id
    ),
    scen AS (
        SELECT case_id, COUNT_BIG(*) AS scenario_count
        FROM pt.pricing_scenario
        WHERE deleted_at IS NULL
        GROUP BY case_id
    )
    SELECT
        d.case_id,
        d.draft_status,
        d.hours_per_month,
        d.bench_loading_pct,
        COALESCE(r.resource_rows, 0) AS resource_rows,
        COALESCE(r.rows_missing_rates, 0) AS rows_missing_rates,
        COALESCE(r.rows_missing_unused, 0) AS rows_missing_unused,
        COALESCE(s.scenario_count, 0) AS scenario_count,
        CASE
            WHEN d.draft_id IS NULL THEN N'no_working_draft'
            WHEN COALESCE(r.resource_rows, 0) = 0 THEN N'no_resources'
            WHEN COALESCE(r.rows_missing_rates, 0) > 0 THEN N'missing_rates'
            WHEN d.hours_per_month IS NULL OR d.hours_per_month <= 0 THEN N'missing_hpm'
            ELSE N'inputs_present'
        END AS calculation_readiness
    FROM draft AS d
    LEFT JOIN res AS r ON r.case_id = d.case_id
    LEFT JOIN scen AS s ON s.case_id = d.case_id
    ORDER BY d.case_id;
END
ELSE
BEGIN
    ;WITH draft AS (
        SELECT
            pc.case_id,
            wd.draft_id,
            wd.draft_status,
            wd.hours_per_month,
            wd.bench_loading_pct
        FROM pt.pricing_case AS pc
        LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    ),
    res AS (
        SELECT
            wd.case_id,
            COUNT_BIG(r.draft_resource_id) AS resource_rows,
            SUM(CASE WHEN r.effective_cost_rate IS NULL OR r.effective_price_rate IS NULL THEN 1 ELSE 0 END) AS rows_missing_rates,
            SUM(CASE WHEN r.unused_capacity_covered IS NULL THEN 1 ELSE 0 END) AS rows_missing_unused
        FROM pt.working_draft AS wd
        LEFT JOIN pt.draft_resource AS r ON r.draft_id = wd.draft_id
        GROUP BY wd.case_id
    )
    SELECT
        d.case_id,
        d.draft_status,
        d.hours_per_month,
        d.bench_loading_pct,
        COALESCE(r.resource_rows, 0) AS resource_rows,
        COALESCE(r.rows_missing_rates, 0) AS rows_missing_rates,
        COALESCE(r.rows_missing_unused, 0) AS rows_missing_unused,
        CAST(0 AS BIGINT) AS scenario_count,
        CASE
            WHEN d.draft_id IS NULL THEN N'no_working_draft'
            WHEN COALESCE(r.resource_rows, 0) = 0 THEN N'no_resources'
            WHEN COALESCE(r.rows_missing_rates, 0) > 0 THEN N'missing_rates'
            WHEN d.hours_per_month IS NULL OR d.hours_per_month <= 0 THEN N'missing_hpm'
            ELSE N'inputs_present'
        END AS calculation_readiness
    FROM draft AS d
    LEFT JOIN res AS r ON r.case_id = d.case_id
    ORDER BY d.case_id;
END;

PRINT N'Done — local_dev_financial_scenario_diagnostics.sql';
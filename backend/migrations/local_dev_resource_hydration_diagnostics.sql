/*
  local_dev_resource_hydration_diagnostics.sql
  READ-ONLY — PriceTrack_Dev.
  Investigate case ↔ working draft ↔ draft_resource hydration for Live Mode.

  Note: API field current_revision (GET /draft/revision) is a SHA-256 hash computed
  in FastAPI from draft resources, additional costs, and working_draft assumptions —
  it is NOT a pt.working_draft column. Use saved_revision (last explicit Save Draft)
  and calculation_revision (draft metadata) below.

  Verified pt.working_draft columns (PriceTrack_Dev): draft_id, case_id, draft_status,
  vertical, currency_code, hours_per_month, bench_loading_pct, discount_pct,
  calculation_revision, applied_scenario_id, updated_at, saved_at, saved_by, saved_revision.

  Run entire script in SSMS 22; share result sets with the development agent.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

IF OBJECT_ID(N'pt.pricing_case', N'U') IS NULL
    OR OBJECT_ID(N'pt.working_draft', N'U') IS NULL
    OR OBJECT_ID(N'pt.draft_resource', N'U') IS NULL
BEGIN
    THROW 59601, N'Expected pt.pricing_case, pt.working_draft, pt.draft_resource', 1;
END;

PRINT N'=== Pricing cases (expect 15) ===';
SELECT
    pc.case_id,
    pc.opportunity_id,
    pc.case_status,
    pc.created_at,
    pc.created_by
FROM pt.pricing_case AS pc
ORDER BY pc.created_at, pc.case_id;

SELECT COUNT_BIG(*) AS pricing_case_count FROM pt.pricing_case;

PRINT N'=== Working drafts per case ===';
SELECT
    pc.case_id,
    wd.draft_id,
    wd.draft_status,
    wd.calculation_revision,
    wd.saved_revision,
    wd.saved_at,
    wd.saved_by,
    wd.updated_at
FROM pt.pricing_case AS pc
LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
ORDER BY pc.created_at, pc.case_id;

PRINT N'=== Cases missing a working draft ===';
SELECT pc.case_id, pc.case_status
FROM pt.pricing_case AS pc
LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
WHERE wd.draft_id IS NULL;

PRINT N'=== Draft resource counts per case (total / onshore / offshore) ===';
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

PRINT N'=== Cases with zero draft resources (still may be valid) ===';
SELECT
    pc.case_id,
    wd.draft_id,
    wd.draft_status
FROM pt.pricing_case AS pc
INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
LEFT JOIN pt.draft_resource AS r ON r.draft_id = wd.draft_id
GROUP BY pc.case_id, wd.draft_id, wd.draft_status
HAVING COUNT_BIG(r.draft_resource_id) = 0;

PRINT N'=== Distinct delivery_side values (canonical check) ===';
SELECT
    r.delivery_side AS delivery_side_raw,
    LOWER(LTRIM(RTRIM(r.delivery_side))) AS delivery_side_normalized,
    COUNT_BIG(*) AS row_count
FROM pt.draft_resource AS r
GROUP BY r.delivery_side, LOWER(LTRIM(RTRIM(r.delivery_side)))
ORDER BY row_count DESC;

PRINT N'=== Orphan draft_resource rows (no working_draft) ===';
SELECT
    r.draft_resource_id,
    r.draft_id,
    r.delivery_side,
    r.role_ref
FROM pt.draft_resource AS r
LEFT JOIN pt.working_draft AS wd ON wd.draft_id = r.draft_id
WHERE wd.draft_id IS NULL;

PRINT N'=== Legacy estimation values (outside Live dropdown roster) ===';
SELECT
    pc.case_id,
    r.draft_resource_id,
    r.delivery_side,
    r.category_snapshot,
    r.role_ref,
    r.experience_snapshot
FROM pt.draft_resource AS r
INNER JOIN pt.working_draft AS wd ON wd.draft_id = r.draft_id
INNER JOIN pt.pricing_case AS pc ON pc.case_id = wd.case_id
WHERE
    (r.role_ref IS NOT NULL AND r.role_ref NOT IN (N'Analyst', N'Senior Analyst', N'Lead Analyst'))
    OR (
        r.experience_snapshot IS NOT NULL
        AND REPLACE(LTRIM(RTRIM(r.experience_snapshot)), NCHAR(8211), N'-')
            NOT IN (N'0-2 yrs', N'3-5 yrs', N'6-9 yrs', N'10+ yrs')
    )
    OR (
        r.category_snapshot IS NOT NULL
        AND LTRIM(RTRIM(r.category_snapshot)) <> N''
        AND r.category_snapshot NOT IN (N'Analytics', N'Data Engineering', N'BI', N'AIML')
    )
ORDER BY pc.case_id, r.delivery_side, r.draft_resource_id;

PRINT N'=== category_snapshot null / empty on draft resources ===';
IF COL_LENGTH(N'pt.draft_resource', N'category_snapshot') IS NOT NULL
BEGIN
    SELECT
        COUNT_BIG(*) AS draft_resource_rows,
        SUM(
            CASE
                WHEN r.category_snapshot IS NULL OR LTRIM(RTRIM(r.category_snapshot)) = N'' THEN 1
                ELSE 0
            END
        ) AS missing_category_snapshot
    FROM pt.draft_resource AS r;
END
ELSE
BEGIN
    SELECT N'category_snapshot column not present' AS note;
END;

IF OBJECT_ID(N'pt.additional_cost_type', N'U') IS NOT NULL
   AND OBJECT_ID(N'pt.draft_additional_cost', N'U') IS NOT NULL
BEGIN
    PRINT N'=== Additional cost types (PT5B) and draft commits per case ===';
    SELECT
        pc.case_id,
        wd.draft_id,
        t.cost_code,
        t.cost_item_name,
        dac.committed_quantity,
        dac.committed_unit_cost,
        dac.committed_months,
        dac.committed_total_cost,
        dac.saved_at
    FROM pt.pricing_case AS pc
    INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    CROSS JOIN pt.additional_cost_type AS t
    LEFT JOIN pt.draft_additional_cost AS dac
        ON dac.draft_id = wd.draft_id AND dac.cost_type_id = t.cost_type_id
    WHERE t.active = 1 AND t.cost_code IN (N'PT5B_1', N'PT5B_2', N'PT5B_3', N'PT5B_4')
    ORDER BY pc.case_id, t.display_order, t.cost_type_id;

    PRINT N'=== Additional cost commit row counts per case ===';
    SELECT
        pc.case_id,
        COUNT_BIG(dac.draft_cost_id) AS draft_additional_cost_rows,
        SUM(CASE WHEN dac.saved_at IS NOT NULL THEN 1 ELSE 0 END) AS saved_cost_rows
    FROM pt.pricing_case AS pc
    INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    LEFT JOIN pt.draft_additional_cost AS dac ON dac.draft_id = wd.draft_id
    GROUP BY pc.case_id
    ORDER BY pc.case_id;
END;

IF OBJECT_ID(N'pt.pricing_scenario', N'U') IS NOT NULL
   AND OBJECT_ID(N'pt.scenario_resource', N'U') IS NOT NULL
BEGIN
    PRINT N'=== scenario_resource count by pricing case ===';
    SELECT
        pc.case_id,
        COUNT_BIG(sr.scenario_resource_id) AS scenario_resource_rows
    FROM pt.pricing_case AS pc
    LEFT JOIN pt.pricing_scenario AS ps
        ON ps.case_id = pc.case_id AND ps.deleted_at IS NULL
    LEFT JOIN pt.scenario_resource AS sr ON sr.scenario_id = ps.scenario_id
    GROUP BY pc.case_id
    ORDER BY pc.case_id;
END;

IF OBJECT_ID(N'pt.pricing_version', N'U') IS NOT NULL
   AND OBJECT_ID(N'pt.version_resource', N'U') IS NOT NULL
BEGIN
    PRINT N'=== version_resource counts (all versions) ===';
    SELECT
        pv.case_id,
        pv.version_id,
        pv.version_number,
        pv.version_status,
        COUNT_BIG(vr.version_resource_id) AS version_resource_rows
    FROM pt.pricing_version AS pv
    LEFT JOIN pt.version_resource AS vr ON vr.version_id = pv.version_id
    GROUP BY pv.case_id, pv.version_id, pv.version_number, pv.version_status
    ORDER BY pv.case_id, pv.version_number;
END;
/*
  local_dev_renewal_submitted_utilization_apply.sql — PriceTrack_Dev only.

  Submitted-case apply scope: PT5A-2026-0012, 0015 (case_status Submitted, Editable working draft,
  historical V1 Submitted + Illustrative approval). Populates SYNTHETIC local-dev utilization on
  pt.pricing_case only — not verified Project Track / resource-system feeds.

  Does NOT modify PT5A-2026-0003, 0006, 0009 (preserved Draft-scope utilization).
  Does NOT modify local_dev_renewal_utilization_*.sql behaviour or historical version snapshots.

  Eligibility rules mirror local_dev_renewal_submitted_utilization_preview.sql and _verify.sql.

  @ConfirmApply = 0, @Execute = 0 — eligibility preview only (no transaction).
  @ConfirmApply = 1, @Execute = 0 — transactional dry-run (UPDATE + checks, then ROLLBACK).
  @ConfirmApply = 1, @Execute = 1 — commit when all guards pass.

  @AcknowledgePricingCaseTriggers must be 1 when @ConfirmApply = 1 and any enabled non-system
  trigger exists on pt.pricing_case (after reviewing trigger list).
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59201, N'Wrong database — run against PriceTrack_Dev only', 1;

IF @@TRANCOUNT > 0
    THROW 59202, N'Open transaction detected — resolve before running apply', 1;

DECLARE @ConfirmApply bit = 0;
DECLARE @Execute bit = 0;
DECLARE @AcknowledgePricingCaseTriggers bit = 0;

IF OBJECT_ID(N'[sandbox_project-track].dbo.salesforce_opportunities', N'U') IS NULL
    THROW 59203, N'sandbox_project-track.dbo.salesforce_opportunities not visible', 1;

DECLARE @DemoUtilization TABLE (
    proposal_number nvarchar(64) NOT NULL PRIMARY KEY,
    prior_sow_weekly_hours decimal(18, 4) NOT NULL,
    actual_weekly_hours decimal(18, 4) NOT NULL
);

INSERT INTO @DemoUtilization (proposal_number, prior_sow_weekly_hours, actual_weekly_hours)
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

/* --- Preserved Draft-scope rows must remain populated (never updated by this script) --- */
IF EXISTS (
    SELECT pp.proposal_number
    FROM @PreservedPopulated AS pp
    LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = pp.proposal_number
    WHERE pc.case_id IS NULL
       OR pc.prior_sow_weekly_hours IS NULL
       OR pc.actual_weekly_hours IS NULL
       OR pc.prior_sow_weekly_hours <> pp.prior_sow_weekly_hours
       OR pc.actual_weekly_hours <> pp.actual_weekly_hours
)
    THROW 59214, N'Preserved Draft-scope utilization (0003, 0006, 0009) must match expected demo values before submitted apply', 1;

/* --- Submitted-scope pricing_case + Salesforce uniqueness (LEFT JOIN — missing rows visible) --- */
PRINT N'=== Submitted-scope proposal / Salesforce match counts (expect 1 / 1 each) ===';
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

IF EXISTS (
    SELECT d.proposal_number
    FROM @DemoUtilization AS d
    LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = d.proposal_number
    GROUP BY d.proposal_number
    HAVING COUNT_BIG(pc.case_id) <> 1
)
    THROW 59210, N'Each submitted-scope proposal must match exactly one pricing_case row', 1;

IF EXISTS (
    SELECT d.proposal_number
    FROM @DemoUtilization AS d
    LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = d.proposal_number
    LEFT JOIN [sandbox_project-track].dbo.salesforce_opportunities AS sf
        ON UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity ID]))), N''))
         = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
    GROUP BY d.proposal_number
    HAVING COUNT_BIG(sf.[Opportunity ID]) <> 1
)
    THROW 59211, N'Each submitted-scope proposal must match exactly one Salesforce opportunity row', 1;

IF EXISTS (
    SELECT d.proposal_number
    FROM @DemoUtilization AS d
    LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = d.proposal_number
    LEFT JOIN [sandbox_project-track].dbo.salesforce_opportunities AS sf
        ON UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity ID]))), N''))
         = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
    WHERE pc.case_id IS NULL
       OR sf.[Opportunity ID] IS NULL
       OR CASE LOWER(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity Type]))))
            WHEN N'renewal' THEN N'Renewal'
            WHEN N'existing renewal' THEN N'Renewal'
            ELSE N'OTHER'
          END <> N'Renewal'
)
    THROW 59212, N'All submitted-scope proposals must classify as Renewal per Salesforce mapping rules', 1;

IF EXISTS (
    SELECT pc_opp.opp_id_norm
    FROM (
        SELECT
            UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N'')) AS opp_id_norm
        FROM @DemoUtilization AS d
        INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = d.proposal_number
    ) AS pc_opp
    WHERE pc_opp.opp_id_norm IS NOT NULL
    GROUP BY pc_opp.opp_id_norm
    HAVING COUNT_BIG(*) > 1
)
    THROW 59213, N'Ambiguous Salesforce opportunity match — duplicate normalized opp_id among submitted-scope demos', 1;

PRINT N'=== Enabled triggers on pt.pricing_case (non-system) ===';
SELECT
    t.name AS trigger_name,
    t.is_instead_of_trigger,
    t.is_disabled,
    t.is_ms_shipped
FROM sys.triggers AS t
WHERE t.parent_id = OBJECT_ID(N'pt.pricing_case', N'U')
  AND t.is_ms_shipped = 0;

IF EXISTS (
    SELECT 1
    FROM sys.triggers AS t
    WHERE t.parent_id = OBJECT_ID(N'pt.pricing_case', N'U')
      AND t.is_disabled = 0
      AND t.is_ms_shipped = 0
      AND t.is_instead_of_trigger = 1
)
    THROW 59216, N'Active INSTEAD OF non-system trigger on pt.pricing_case — resolve before apply', 1;

DECLARE @Targets TABLE (
    case_id uniqueidentifier NOT NULL PRIMARY KEY,
    proposal_number nvarchar(64) NOT NULL,
    prior_sow_weekly_hours decimal(18, 4) NOT NULL,
    actual_weekly_hours decimal(18, 4) NOT NULL,
    contract_end_date_baseline date NULL
);

INSERT INTO @Targets (case_id, proposal_number, prior_sow_weekly_hours, actual_weekly_hours, contract_end_date_baseline)
SELECT
    pc.case_id,
    d.proposal_number,
    d.prior_sow_weekly_hours,
    d.actual_weekly_hours,
    pc.contract_end_date
FROM @DemoUtilization AS d
INNER JOIN @SubmittedApplyScope AS sa ON sa.proposal_number = d.proposal_number
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = d.proposal_number
INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
INNER JOIN [sandbox_project-track].dbo.salesforce_opportunities AS sf
    ON UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity ID]))), N''))
     = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
WHERE pc.case_status = N'Submitted'
  AND wd.draft_status = N'Editable'
  AND wd.saved_at IS NULL
  AND wd.saved_revision IS NULL
  AND CASE LOWER(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity Type]))))
        WHEN N'renewal' THEN N'Renewal'
        WHEN N'existing renewal' THEN N'Renewal'
        ELSE N'OTHER'
    END = N'Renewal'
  AND pc.prior_sow_weekly_hours IS NULL
  AND pc.actual_weekly_hours IS NULL
  AND (
      SELECT COUNT_BIG(*)
      FROM pt.working_draft AS wd2
      WHERE wd2.case_id = pc.case_id
  ) = 1
  AND EXISTS (
      SELECT 1
      FROM pt.pricing_version AS pv
      WHERE pv.case_id = pc.case_id
        AND pv.version_number = 1
        AND pv.version_status = N'Submitted'
        AND pv.submitted_at IS NOT NULL
        AND pv.approved_at IS NULL
  )
  AND NOT EXISTS (
      SELECT 1
      FROM pt.pricing_version AS pv
      WHERE pv.case_id = pc.case_id AND pv.version_status = N'Approved'
  )
  AND NOT EXISTS (
      SELECT 1
      FROM pt.approval_request AS ar
      INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
      WHERE pv.case_id = pc.case_id AND ar.status = N'Pending'
  )
  AND (
      SELECT COUNT_BIG(*)
      FROM pt.approval_request AS ar
      INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
      WHERE pv.case_id = pc.case_id
        AND pv.version_number = 1
        AND ar.status = N'Illustrative'
        AND CHARINDEX(N'PROVISIONAL', CONVERT(nvarchar(max), ar.route_snapshot)) > 0
  ) = 1;

DECLARE @EligibleTargetCount int = (SELECT COUNT(*) FROM @Targets);
DECLARE @ExpectedTargetCount int = 2;

SELECT N'APPLY_TARGETS' AS phase, @EligibleTargetCount AS eligible_target_count, @ExpectedTargetCount AS expected_target_count;
SELECT * FROM @Targets;

IF @ConfirmApply = 0
BEGIN
    PRINT N'Preview only — set @ConfirmApply = 1 and @AcknowledgePricingCaseTriggers = 1 when non-system triggers are present.';
    RETURN;
END;

IF EXISTS (
    SELECT 1
    FROM sys.triggers AS t
    WHERE t.parent_id = OBJECT_ID(N'pt.pricing_case', N'U')
      AND t.is_disabled = 0
      AND t.is_ms_shipped = 0
)
AND @AcknowledgePricingCaseTriggers = 0
    THROW 59215, N'Set @AcknowledgePricingCaseTriggers = 1 after reviewing enabled non-system pt.pricing_case triggers', 1;

IF @EligibleTargetCount <> @ExpectedTargetCount
    THROW 59204, N'Eligible target count does not equal expected submitted apply scope (2)', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    IF EXISTS (
        SELECT 1
        FROM sys.triggers AS t
        WHERE t.parent_id = OBJECT_ID(N'pt.pricing_case', N'U')
          AND t.is_disabled = 0
          AND t.is_ms_shipped = 0
          AND t.is_instead_of_trigger = 1
    )
        THROW 59216, N'TXN GUARD FAILED: enabled INSTEAD OF trigger on pt.pricing_case', 1;

    DECLARE @LockedTargets TABLE (
        case_id uniqueidentifier NOT NULL PRIMARY KEY,
        proposal_number nvarchar(64) NOT NULL,
        prior_sow_weekly_hours decimal(18, 4) NOT NULL,
        actual_weekly_hours decimal(18, 4) NOT NULL,
        contract_end_date_baseline date NULL
    );

    /* Preserve Draft-scope utilization rows — lock before any mutation */
    DECLARE @PreservedUtilizationTxn TABLE (
        proposal_number nvarchar(64) NOT NULL PRIMARY KEY,
        prior_sow_weekly_hours decimal(18, 4) NOT NULL,
        actual_weekly_hours decimal(18, 4) NOT NULL
    );
    INSERT INTO @PreservedUtilizationTxn (proposal_number, prior_sow_weekly_hours, actual_weekly_hours)
    SELECT pp.proposal_number, pc.prior_sow_weekly_hours, pc.actual_weekly_hours
    FROM @PreservedPopulated AS pp
    INNER JOIN pt.pricing_case AS pc WITH (UPDLOCK, HOLDLOCK) ON pc.proposal_number = pp.proposal_number
    WHERE pc.prior_sow_weekly_hours = pp.prior_sow_weekly_hours
      AND pc.actual_weekly_hours = pp.actual_weekly_hours;

    IF (SELECT COUNT(*) FROM @PreservedUtilizationTxn) <> 3
        THROW 59217, N'Preserved Draft-scope utilization rows could not be locked at expected values inside transaction', 1;

    INSERT INTO @LockedTargets (case_id, proposal_number, prior_sow_weekly_hours, actual_weekly_hours, contract_end_date_baseline)
    SELECT t.case_id, t.proposal_number, t.prior_sow_weekly_hours, t.actual_weekly_hours, t.contract_end_date_baseline
    FROM @Targets AS t
    INNER JOIN pt.pricing_case AS pc WITH (UPDLOCK, HOLDLOCK) ON pc.case_id = t.case_id
    INNER JOIN pt.working_draft AS wd WITH (UPDLOCK, HOLDLOCK) ON wd.case_id = pc.case_id
    INNER JOIN pt.pricing_version AS pv_v1 WITH (UPDLOCK, HOLDLOCK)
        ON pv_v1.case_id = pc.case_id
       AND pv_v1.version_number = 1
       AND pv_v1.version_status = N'Submitted'
    INNER JOIN [sandbox_project-track].dbo.salesforce_opportunities AS sf
        ON UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity ID]))), N''))
         = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
    WHERE pc.case_status = N'Submitted'
      AND wd.draft_status = N'Editable'
      AND wd.saved_at IS NULL
      AND wd.saved_revision IS NULL
      AND CASE LOWER(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity Type]))))
            WHEN N'renewal' THEN N'Renewal'
            WHEN N'existing renewal' THEN N'Renewal'
            ELSE N'OTHER'
        END = N'Renewal'
      AND pc.prior_sow_weekly_hours IS NULL
      AND pc.actual_weekly_hours IS NULL
      AND (
          SELECT COUNT_BIG(*)
          FROM pt.working_draft AS wd2
          WHERE wd2.case_id = pc.case_id
      ) = 1
      AND EXISTS (
          SELECT 1
          FROM pt.pricing_version AS pv
          WHERE pv.case_id = pc.case_id
            AND pv.version_number = 1
            AND pv.version_status = N'Submitted'
            AND pv.submitted_at IS NOT NULL
            AND pv.approved_at IS NULL
      )
      AND NOT EXISTS (
          SELECT 1
          FROM pt.pricing_version AS pv
          WHERE pv.case_id = pc.case_id AND pv.version_status = N'Approved'
      )
      AND NOT EXISTS (
          SELECT 1
          FROM pt.approval_request AS ar
          INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
          WHERE pv.case_id = pc.case_id AND ar.status = N'Pending'
      )
      AND (
          SELECT COUNT_BIG(*)
          FROM pt.approval_request AS ar
          INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
          WHERE pv.case_id = pc.case_id
            AND pv.version_number = 1
            AND ar.status = N'Illustrative'
            AND CHARINDEX(N'PROVISIONAL', CONVERT(nvarchar(max), ar.route_snapshot)) > 0
      ) = 1;

    IF (SELECT COUNT(*) FROM @LockedTargets) <> @ExpectedTargetCount
        THROW 59205, N'Locked eligible count mismatch inside transaction', 1;

    /* --- Pre-update baselines (schema-derived temp tables; scoped to @LockedTargets) --- */
    IF OBJECT_ID(N'tempdb..#WdBaseline') IS NOT NULL DROP TABLE #WdBaseline;
    IF OBJECT_ID(N'tempdb..#DrBaseline') IS NOT NULL DROP TABLE #DrBaseline;
    IF OBJECT_ID(N'tempdb..#DacBaseline') IS NOT NULL DROP TABLE #DacBaseline;
    IF OBJECT_ID(N'tempdb..#PsSnapshotBaseline') IS NOT NULL DROP TABLE #PsSnapshotBaseline;
    IF OBJECT_ID(N'tempdb..#SrBaseline') IS NOT NULL DROP TABLE #SrBaseline;
    IF OBJECT_ID(N'tempdb..#ResBaseline') IS NOT NULL DROP TABLE #ResBaseline;
    IF OBJECT_ID(N'tempdb..#SacBaseline') IS NOT NULL DROP TABLE #SacBaseline;
    IF OBJECT_ID(N'tempdb..#PcBaseline') IS NOT NULL DROP TABLE #PcBaseline;
    IF OBJECT_ID(N'tempdb..#PvBaseline') IS NOT NULL DROP TABLE #PvBaseline;
    IF OBJECT_ID(N'tempdb..#VfrBaseline') IS NOT NULL DROP TABLE #VfrBaseline;
    IF OBJECT_ID(N'tempdb..#VrBaseline') IS NOT NULL DROP TABLE #VrBaseline;
    IF OBJECT_ID(N'tempdb..#VacBaseline') IS NOT NULL DROP TABLE #VacBaseline;
    IF OBJECT_ID(N'tempdb..#VcBaseline') IS NOT NULL DROP TABLE #VcBaseline;
    IF OBJECT_ID(N'tempdb..#VprBaseline') IS NOT NULL DROP TABLE #VprBaseline;

    DECLARE @HasCaseDisplayId bit = CASE WHEN COL_LENGTH(N'pt.pricing_case', N'case_display_id') IS NOT NULL THEN 1 ELSE 0 END;
    DECLARE @HasVersionCola bit = CASE WHEN OBJECT_ID(N'pt.version_cola', N'U') IS NOT NULL THEN 1 ELSE 0 END;
    DECLARE @HasVersionProvisionalResult bit = CASE WHEN OBJECT_ID(N'pt.version_provisional_result', N'U') IS NOT NULL THEN 1 ELSE 0 END;
    IF OBJECT_ID(N'tempdb..#ArBaseline') IS NOT NULL DROP TABLE #ArBaseline;
    IF OBJECT_ID(N'tempdb..#AsBaseline') IS NOT NULL DROP TABLE #AsBaseline;
    IF OBJECT_ID(N'tempdb..#AdBaseline') IS NOT NULL DROP TABLE #AdBaseline;

    SELECT TOP (0)
        wd.case_id,
        wd.draft_id,
        wd.draft_status,
        wd.vertical,
        wd.currency_code,
        wd.hours_per_month,
        wd.bench_loading_pct,
        wd.discount_pct,
        wd.calculation_revision,
        wd.applied_scenario_id,
        wd.saved_at,
        wd.saved_by,
        wd.saved_revision
    INTO #WdBaseline
    FROM pt.working_draft AS wd;

    INSERT INTO #WdBaseline
    SELECT
        wd.case_id,
        wd.draft_id,
        wd.draft_status,
        wd.vertical,
        wd.currency_code,
        wd.hours_per_month,
        wd.bench_loading_pct,
        wd.discount_pct,
        wd.calculation_revision,
        wd.applied_scenario_id,
        wd.saved_at,
        wd.saved_by,
        wd.saved_revision
    FROM pt.working_draft AS wd WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @LockedTargets AS lt ON lt.case_id = wd.case_id;

    SELECT TOP (0)
        dr.draft_resource_id,
        dr.draft_id,
        CAST(NULL AS uniqueidentifier) AS case_id,
        dr.delivery_side,
        dr.category_snapshot,
        dr.role_ref,
        dr.experience_snapshot,
        dr.location_type,
        dr.people,
        dr.months,
        dr.billability_pct,
        dr.unused_capacity_covered,
        dr.original_cost_rate,
        dr.original_price_rate,
        dr.effective_cost_rate,
        dr.effective_price_rate,
        dr.rate_source_ref,
        dr.rate_currency,
        dr.notes
    INTO #DrBaseline
    FROM pt.draft_resource AS dr;

    INSERT INTO #DrBaseline
    SELECT
        dr.draft_resource_id,
        dr.draft_id,
        wb.case_id,
        dr.delivery_side,
        dr.category_snapshot,
        dr.role_ref,
        dr.experience_snapshot,
        dr.location_type,
        dr.people,
        dr.months,
        dr.billability_pct,
        dr.unused_capacity_covered,
        dr.original_cost_rate,
        dr.original_price_rate,
        dr.effective_cost_rate,
        dr.effective_price_rate,
        dr.rate_source_ref,
        dr.rate_currency,
        dr.notes
    FROM pt.draft_resource AS dr WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN #WdBaseline AS wb ON wb.draft_id = dr.draft_id;

    SELECT TOP (0)
        dac.draft_cost_id,
        dac.draft_id,
        CAST(NULL AS uniqueidentifier) AS case_id,
        dac.cost_type_id,
        dac.committed_quantity,
        dac.committed_unit_cost,
        dac.committed_months,
        dac.committed_total_cost,
        dac.saved_by,
        dac.saved_at
    INTO #DacBaseline
    FROM pt.draft_additional_cost AS dac;

    INSERT INTO #DacBaseline
    SELECT
        dac.draft_cost_id,
        dac.draft_id,
        wb.case_id,
        dac.cost_type_id,
        dac.committed_quantity,
        dac.committed_unit_cost,
        dac.committed_months,
        dac.committed_total_cost,
        dac.saved_by,
        dac.saved_at
    FROM pt.draft_additional_cost AS dac WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN #WdBaseline AS wb ON wb.draft_id = dac.draft_id;

    SELECT TOP (0)
        ps.scenario_id,
        ps.case_id,
        ps.draft_id,
        ps.scenario_name,
        ps.scenario_kind,
        ps.input_fingerprint,
        ps.created_by,
        ps.created_at,
        ps.deleted_at,
        ps.captured_draft_revision,
        ps.snapshot_contract_version
    INTO #PsSnapshotBaseline
    FROM pt.pricing_scenario AS ps;

    INSERT INTO #PsSnapshotBaseline
    SELECT
        ps.scenario_id,
        ps.case_id,
        ps.draft_id,
        ps.scenario_name,
        ps.scenario_kind,
        ps.input_fingerprint,
        ps.created_by,
        ps.created_at,
        ps.deleted_at,
        ps.captured_draft_revision,
        ps.snapshot_contract_version
    FROM pt.pricing_scenario AS ps WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @LockedTargets AS lt ON lt.case_id = ps.case_id;

    SELECT TOP (0)
        sr.scenario_id,
        sr.hours_per_month,
        sr.bench_loading_pct,
        sr.discount_pct,
        sr.currency_code,
        sr.calculation_revision,
        sr.total_cost,
        sr.total_revenue,
        sr.cm_pct,
        sr.projected_gm_pct,
        sr.calculated_at,
        sr.is_renewal_snapshot,
        sr.cola_fraction_snapshot,
        sr.project_vertical_snapshot,
        sr.onshore_gm_ratio_snapshot,
        sr.offshore_gm_ratio_snapshot,
        sr.overall_gm_ratio_snapshot
    INTO #SrBaseline
    FROM pt.scenario_result AS sr;

    INSERT INTO #SrBaseline
    SELECT
        sr.scenario_id,
        sr.hours_per_month,
        sr.bench_loading_pct,
        sr.discount_pct,
        sr.currency_code,
        sr.calculation_revision,
        sr.total_cost,
        sr.total_revenue,
        sr.cm_pct,
        sr.projected_gm_pct,
        sr.calculated_at,
        sr.is_renewal_snapshot,
        sr.cola_fraction_snapshot,
        sr.project_vertical_snapshot,
        sr.onshore_gm_ratio_snapshot,
        sr.offshore_gm_ratio_snapshot,
        sr.overall_gm_ratio_snapshot
    FROM pt.scenario_result AS sr WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN #PsSnapshotBaseline AS psb ON psb.scenario_id = sr.scenario_id;

    SELECT TOP (0)
        res.scenario_resource_id,
        res.scenario_id,
        res.source_draft_resource_id,
        res.delivery_side,
        res.category_snapshot,
        res.role_ref,
        res.people,
        res.months,
        res.billability_pct,
        res.unused_capacity_covered,
        res.original_cost_rate,
        res.original_price_rate,
        res.rate_source_ref,
        res.experience_snapshot,
        res.location_type,
        res.notes,
        res.rate_currency,
        res.cost_rate,
        res.price_rate
    INTO #ResBaseline
    FROM pt.scenario_resource AS res;

    INSERT INTO #ResBaseline
    SELECT
        res.scenario_resource_id,
        res.scenario_id,
        res.source_draft_resource_id,
        res.delivery_side,
        res.category_snapshot,
        res.role_ref,
        res.people,
        res.months,
        res.billability_pct,
        res.unused_capacity_covered,
        res.original_cost_rate,
        res.original_price_rate,
        res.rate_source_ref,
        res.experience_snapshot,
        res.location_type,
        res.notes,
        res.rate_currency,
        res.cost_rate,
        res.price_rate
    FROM pt.scenario_resource AS res WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN #PsSnapshotBaseline AS psb ON psb.scenario_id = res.scenario_id;

    SELECT TOP (0)
        sac.scenario_cost_id,
        sac.scenario_id,
        sac.cost_type_id,
        sac.quantity,
        sac.unit_cost,
        sac.months
    INTO #SacBaseline
    FROM pt.scenario_additional_cost AS sac;

    INSERT INTO #SacBaseline
    SELECT sac.scenario_cost_id, sac.scenario_id, sac.cost_type_id, sac.quantity, sac.unit_cost, sac.months
    FROM pt.scenario_additional_cost AS sac WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN #PsSnapshotBaseline AS psb ON psb.scenario_id = sac.scenario_id;

    SELECT TOP (0) pc.*
    INTO #PcBaseline
    FROM pt.pricing_case AS pc;

    INSERT INTO #PcBaseline
    SELECT pc.*
    FROM pt.pricing_case AS pc WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @LockedTargets AS lt ON lt.case_id = pc.case_id;

    SELECT TOP (0) pv.*
    INTO #PvBaseline
    FROM pt.pricing_version AS pv;

    INSERT INTO #PvBaseline
    SELECT pv.*
    FROM pt.pricing_version AS pv WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @LockedTargets AS lt ON lt.case_id = pv.case_id;

    SELECT TOP (0) vfr.*
    INTO #VfrBaseline
    FROM pt.version_financial_result AS vfr;

    INSERT INTO #VfrBaseline
    SELECT vfr.*
    FROM pt.version_financial_result AS vfr WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN #PvBaseline AS pb ON pb.version_id = vfr.version_id;

    IF OBJECT_ID(N'pt.version_resource', N'U') IS NOT NULL
    BEGIN
        SELECT TOP (0) vr.*
        INTO #VrBaseline
        FROM pt.version_resource AS vr;

        INSERT INTO #VrBaseline
        SELECT vr.*
        FROM pt.version_resource AS vr WITH (UPDLOCK, HOLDLOCK)
        INNER JOIN #PvBaseline AS pb ON pb.version_id = vr.version_id;
    END;

    IF OBJECT_ID(N'pt.version_additional_cost', N'U') IS NOT NULL
    BEGIN
        SELECT TOP (0) vac.*
        INTO #VacBaseline
        FROM pt.version_additional_cost AS vac;

        INSERT INTO #VacBaseline
        SELECT vac.*
        FROM pt.version_additional_cost AS vac WITH (UPDLOCK, HOLDLOCK)
        INNER JOIN #PvBaseline AS pb ON pb.version_id = vac.version_id;
    END;

    IF @HasVersionCola = 1
    BEGIN
        SELECT TOP (0) vc.*
        INTO #VcBaseline
        FROM pt.version_cola AS vc;

        INSERT INTO #VcBaseline
        SELECT vc.*
        FROM pt.version_cola AS vc WITH (UPDLOCK, HOLDLOCK)
        INNER JOIN #PvBaseline AS pb ON pb.version_id = vc.version_id;
    END;

    IF @HasVersionProvisionalResult = 1
    BEGIN
        SELECT TOP (0) vpr.*
        INTO #VprBaseline
        FROM pt.version_provisional_result AS vpr;

        INSERT INTO #VprBaseline
        SELECT vpr.*
        FROM pt.version_provisional_result AS vpr WITH (UPDLOCK, HOLDLOCK)
        INNER JOIN #PvBaseline AS pb ON pb.version_id = vpr.version_id;
    END;

    SELECT TOP (0)
        ar.approval_request_id,
        ar.version_id,
        ar.governance_version_id,
        ar.status,
        ar.submitted_at,
        ar.requested_by,
        ar.route_snapshot
    INTO #ArBaseline
    FROM pt.approval_request AS ar;

    INSERT INTO #ArBaseline
    SELECT
        ar.approval_request_id,
        ar.version_id,
        ar.governance_version_id,
        ar.status,
        ar.submitted_at,
        ar.requested_by,
        ar.route_snapshot
    FROM pt.approval_request AS ar WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN #PvBaseline AS pb ON pb.version_id = ar.version_id;

    SELECT TOP (0)
        s.step_id,
        s.approval_request_id,
        s.reviewer_role_key,
        s.reviewer_user_id,
        s.sequence_number,
        s.status
    INTO #AsBaseline
    FROM pt.approval_step AS s;

    INSERT INTO #AsBaseline
    SELECT
        s.step_id,
        s.approval_request_id,
        s.reviewer_role_key,
        s.reviewer_user_id,
        s.sequence_number,
        s.status
    FROM pt.approval_step AS s WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN #ArBaseline AS arb ON arb.approval_request_id = s.approval_request_id;

    IF OBJECT_ID(N'pt.approval_decision', N'U') IS NOT NULL
    BEGIN
        SELECT TOP (0)
            d.decision_id,
            d.step_id,
            d.actor_user_id,
            d.decision,
            d.comments,
            d.decided_at
        INTO #AdBaseline
        FROM pt.approval_decision AS d;

        INSERT INTO #AdBaseline
        SELECT d.decision_id, d.step_id, d.actor_user_id, d.decision, d.comments, d.decided_at
        FROM pt.approval_decision AS d WITH (UPDLOCK, HOLDLOCK)
        INNER JOIN #AsBaseline AS ast ON ast.step_id = d.step_id;
    END;

    UPDATE pc
    SET
        pc.prior_sow_weekly_hours = lt.prior_sow_weekly_hours,
        pc.actual_weekly_hours = lt.actual_weekly_hours
    FROM pt.pricing_case AS pc
    INNER JOIN @LockedTargets AS lt ON lt.case_id = pc.case_id
    WHERE pc.prior_sow_weekly_hours IS NULL
      AND pc.actual_weekly_hours IS NULL;

    DECLARE @RowsUpdated int = @@ROWCOUNT;
    IF @RowsUpdated <> @ExpectedTargetCount
        THROW 59206, N'Updated row count mismatch', 1;

    IF EXISTS (
        SELECT 1
        FROM pt.pricing_case AS pc
        INNER JOIN @LockedTargets AS lt ON lt.case_id = pc.case_id
        WHERE pc.prior_sow_weekly_hours IS NULL
           OR pc.actual_weekly_hours IS NULL
           OR pc.prior_sow_weekly_hours <> lt.prior_sow_weekly_hours
           OR pc.actual_weekly_hours <> lt.actual_weekly_hours
    )
        THROW 59207, N'Post-update utilization values do not equal intended demo values', 1;

    IF EXISTS (
        SELECT 1
        FROM pt.pricing_case AS pc
        INNER JOIN @LockedTargets AS lt ON lt.case_id = pc.case_id
        WHERE (pc.contract_end_date IS NULL AND lt.contract_end_date_baseline IS NOT NULL)
           OR (pc.contract_end_date IS NOT NULL AND lt.contract_end_date_baseline IS NULL)
           OR pc.contract_end_date <> lt.contract_end_date_baseline
    )
        THROW 59208, N'contract_end_date changed — rolling back', 1;

    /* pricing_case business columns (excluding utilization and optional DB-managed updated_at; case_display_id when present) */
    IF @HasCaseDisplayId = 1
    BEGIN
        IF EXISTS (
            SELECT b.case_id, b.opportunity_id, b.proposal_number, b.case_status, b.created_by, b.created_at, b.contract_end_date, b.case_display_id
            FROM #PcBaseline AS b
            INNER JOIN pt.pricing_case AS pc ON pc.case_id = b.case_id
            EXCEPT
            SELECT pc.case_id, pc.opportunity_id, pc.proposal_number, pc.case_status, pc.created_by, pc.created_at, pc.contract_end_date, pc.case_display_id
            FROM pt.pricing_case AS pc
            INNER JOIN @LockedTargets AS lt ON lt.case_id = pc.case_id
        )
        OR EXISTS (
            SELECT pc.case_id, pc.opportunity_id, pc.proposal_number, pc.case_status, pc.created_by, pc.created_at, pc.contract_end_date, pc.case_display_id
            FROM pt.pricing_case AS pc
            INNER JOIN @LockedTargets AS lt ON lt.case_id = pc.case_id
            EXCEPT
            SELECT b.case_id, b.opportunity_id, b.proposal_number, b.case_status, b.created_by, b.created_at, b.contract_end_date, b.case_display_id
            FROM #PcBaseline AS b
            INNER JOIN pt.pricing_case AS pc2 ON pc2.case_id = b.case_id
        )
            THROW 59232, N'Post-update failed: pricing_case business columns changed in target scope', 1;
    END
    ELSE
    BEGIN
        IF EXISTS (
            SELECT b.case_id, b.opportunity_id, b.proposal_number, b.case_status, b.created_by, b.created_at, b.contract_end_date
            FROM #PcBaseline AS b
            INNER JOIN pt.pricing_case AS pc ON pc.case_id = b.case_id
            EXCEPT
            SELECT pc.case_id, pc.opportunity_id, pc.proposal_number, pc.case_status, pc.created_by, pc.created_at, pc.contract_end_date
            FROM pt.pricing_case AS pc
            INNER JOIN @LockedTargets AS lt ON lt.case_id = pc.case_id
        )
        OR EXISTS (
            SELECT pc.case_id, pc.opportunity_id, pc.proposal_number, pc.case_status, pc.created_by, pc.created_at, pc.contract_end_date
            FROM pt.pricing_case AS pc
            INNER JOIN @LockedTargets AS lt ON lt.case_id = pc.case_id
            EXCEPT
            SELECT b.case_id, b.opportunity_id, b.proposal_number, b.case_status, b.created_by, b.created_at, b.contract_end_date
            FROM #PcBaseline AS b
            INNER JOIN pt.pricing_case AS pc2 ON pc2.case_id = b.case_id
        )
            THROW 59232, N'Post-update failed: pricing_case business columns changed in target scope', 1;
    END;

    /* --- Post-update baseline comparison (scoped EXCEPT — target case_ids only) --- */
    IF EXISTS (
        SELECT case_id, draft_id, draft_status, vertical, currency_code, hours_per_month, bench_loading_pct,
               discount_pct, calculation_revision, applied_scenario_id, saved_at, saved_by, saved_revision
        FROM #WdBaseline
        EXCEPT
        SELECT wd.case_id, wd.draft_id, wd.draft_status, wd.vertical, wd.currency_code, wd.hours_per_month,
               wd.bench_loading_pct, wd.discount_pct, wd.calculation_revision, wd.applied_scenario_id,
               wd.saved_at, wd.saved_by, wd.saved_revision
        FROM pt.working_draft AS wd
        INNER JOIN @LockedTargets AS lt ON lt.case_id = wd.case_id
    )
    OR EXISTS (
        SELECT wd.case_id, wd.draft_id, wd.draft_status, wd.vertical, wd.currency_code, wd.hours_per_month,
               wd.bench_loading_pct, wd.discount_pct, wd.calculation_revision, wd.applied_scenario_id,
               wd.saved_at, wd.saved_by, wd.saved_revision
        FROM pt.working_draft AS wd
        INNER JOIN @LockedTargets AS lt ON lt.case_id = wd.case_id
        EXCEPT
        SELECT case_id, draft_id, draft_status, vertical, currency_code, hours_per_month, bench_loading_pct,
               discount_pct, calculation_revision, applied_scenario_id, saved_at, saved_by, saved_revision
        FROM #WdBaseline
    )
        THROW 59220, N'Post-update failed: working_draft baseline changed in target scope', 1;

    IF EXISTS (
        SELECT draft_resource_id, draft_id, case_id, delivery_side, category_snapshot, role_ref,
               experience_snapshot, location_type, people, months, billability_pct, unused_capacity_covered,
               original_cost_rate, original_price_rate, effective_cost_rate, effective_price_rate,
               rate_source_ref, rate_currency, notes
        FROM #DrBaseline
        EXCEPT
        SELECT dr.draft_resource_id, dr.draft_id, wb.case_id, dr.delivery_side, dr.category_snapshot, dr.role_ref,
               dr.experience_snapshot, dr.location_type, dr.people, dr.months, dr.billability_pct,
               dr.unused_capacity_covered, dr.original_cost_rate, dr.original_price_rate, dr.effective_cost_rate,
               dr.effective_price_rate, dr.rate_source_ref, dr.rate_currency, dr.notes
        FROM pt.draft_resource AS dr
        INNER JOIN #WdBaseline AS wb ON wb.draft_id = dr.draft_id
    )
    OR EXISTS (
        SELECT dr.draft_resource_id, dr.draft_id, wb.case_id, dr.delivery_side, dr.category_snapshot, dr.role_ref,
               dr.experience_snapshot, dr.location_type, dr.people, dr.months, dr.billability_pct,
               dr.unused_capacity_covered, dr.original_cost_rate, dr.original_price_rate, dr.effective_cost_rate,
               dr.effective_price_rate, dr.rate_source_ref, dr.rate_currency, dr.notes
        FROM pt.draft_resource AS dr
        INNER JOIN #WdBaseline AS wb ON wb.draft_id = dr.draft_id
        EXCEPT
        SELECT draft_resource_id, draft_id, case_id, delivery_side, category_snapshot, role_ref,
               experience_snapshot, location_type, people, months, billability_pct, unused_capacity_covered,
               original_cost_rate, original_price_rate, effective_cost_rate, effective_price_rate,
               rate_source_ref, rate_currency, notes
        FROM #DrBaseline
    )
        THROW 59221, N'Post-update failed: draft_resource baseline changed in target scope', 1;

    IF EXISTS (
        SELECT draft_cost_id, draft_id, case_id, cost_type_id, committed_quantity, committed_unit_cost,
               committed_months, committed_total_cost, saved_by, saved_at
        FROM #DacBaseline
        EXCEPT
        SELECT dac.draft_cost_id, dac.draft_id, wb.case_id, dac.cost_type_id, dac.committed_quantity,
               dac.committed_unit_cost, dac.committed_months, dac.committed_total_cost, dac.saved_by, dac.saved_at
        FROM pt.draft_additional_cost AS dac
        INNER JOIN #WdBaseline AS wb ON wb.draft_id = dac.draft_id
    )
    OR EXISTS (
        SELECT dac.draft_cost_id, dac.draft_id, wb.case_id, dac.cost_type_id, dac.committed_quantity,
               dac.committed_unit_cost, dac.committed_months, dac.committed_total_cost, dac.saved_by, dac.saved_at
        FROM pt.draft_additional_cost AS dac
        INNER JOIN #WdBaseline AS wb ON wb.draft_id = dac.draft_id
        EXCEPT
        SELECT draft_cost_id, draft_id, case_id, cost_type_id, committed_quantity, committed_unit_cost,
               committed_months, committed_total_cost, saved_by, saved_at
        FROM #DacBaseline
    )
        THROW 59222, N'Post-update failed: draft_additional_cost baseline changed in target scope', 1;

    IF EXISTS (
        SELECT scenario_id, case_id, draft_id, scenario_name, scenario_kind, input_fingerprint,
               created_by, created_at, deleted_at, captured_draft_revision, snapshot_contract_version
        FROM #PsSnapshotBaseline
        EXCEPT
        SELECT ps.scenario_id, ps.case_id, ps.draft_id, ps.scenario_name, ps.scenario_kind, ps.input_fingerprint,
               ps.created_by, ps.created_at, ps.deleted_at, ps.captured_draft_revision, ps.snapshot_contract_version
        FROM pt.pricing_scenario AS ps
        INNER JOIN @LockedTargets AS lt ON lt.case_id = ps.case_id
    )
    OR EXISTS (
        SELECT ps.scenario_id, ps.case_id, ps.draft_id, ps.scenario_name, ps.scenario_kind, ps.input_fingerprint,
               ps.created_by, ps.created_at, ps.deleted_at, ps.captured_draft_revision, ps.snapshot_contract_version
        FROM pt.pricing_scenario AS ps
        INNER JOIN @LockedTargets AS lt ON lt.case_id = ps.case_id
        EXCEPT
        SELECT scenario_id, case_id, draft_id, scenario_name, scenario_kind, input_fingerprint,
               created_by, created_at, deleted_at, captured_draft_revision, snapshot_contract_version
        FROM #PsSnapshotBaseline
    )
        THROW 59223, N'Post-update failed: pricing_scenario snapshot baseline changed in target scope', 1;

    IF EXISTS (
        SELECT scenario_id, hours_per_month, bench_loading_pct, discount_pct, currency_code, calculation_revision,
               total_cost, total_revenue, cm_pct, projected_gm_pct, calculated_at,
               is_renewal_snapshot, cola_fraction_snapshot, project_vertical_snapshot,
               onshore_gm_ratio_snapshot, offshore_gm_ratio_snapshot, overall_gm_ratio_snapshot
        FROM #SrBaseline
        EXCEPT
        SELECT sr.scenario_id, sr.hours_per_month, sr.bench_loading_pct, sr.discount_pct, sr.currency_code,
               sr.calculation_revision, sr.total_cost, sr.total_revenue, sr.cm_pct, sr.projected_gm_pct,
               sr.calculated_at, sr.is_renewal_snapshot, sr.cola_fraction_snapshot, sr.project_vertical_snapshot,
               sr.onshore_gm_ratio_snapshot, sr.offshore_gm_ratio_snapshot, sr.overall_gm_ratio_snapshot
        FROM pt.scenario_result AS sr
        INNER JOIN #PsSnapshotBaseline AS psb ON psb.scenario_id = sr.scenario_id
    )
    OR EXISTS (
        SELECT sr.scenario_id, sr.hours_per_month, sr.bench_loading_pct, sr.discount_pct, sr.currency_code,
               sr.calculation_revision, sr.total_cost, sr.total_revenue, sr.cm_pct, sr.projected_gm_pct,
               sr.calculated_at, sr.is_renewal_snapshot, sr.cola_fraction_snapshot, sr.project_vertical_snapshot,
               sr.onshore_gm_ratio_snapshot, sr.offshore_gm_ratio_snapshot, sr.overall_gm_ratio_snapshot
        FROM pt.scenario_result AS sr
        INNER JOIN #PsSnapshotBaseline AS psb ON psb.scenario_id = sr.scenario_id
        EXCEPT
        SELECT scenario_id, hours_per_month, bench_loading_pct, discount_pct, currency_code, calculation_revision,
               total_cost, total_revenue, cm_pct, projected_gm_pct, calculated_at,
               is_renewal_snapshot, cola_fraction_snapshot, project_vertical_snapshot,
               onshore_gm_ratio_snapshot, offshore_gm_ratio_snapshot, overall_gm_ratio_snapshot
        FROM #SrBaseline
    )
        THROW 59224, N'Post-update failed: scenario_result financial baseline changed in target scope', 1;

    IF EXISTS (
        SELECT scenario_resource_id, scenario_id, source_draft_resource_id, delivery_side, category_snapshot, role_ref,
               people, months, billability_pct, unused_capacity_covered, original_cost_rate, original_price_rate,
               rate_source_ref, experience_snapshot, location_type, notes, rate_currency, cost_rate, price_rate
        FROM #ResBaseline
        EXCEPT
        SELECT res.scenario_resource_id, res.scenario_id, res.source_draft_resource_id, res.delivery_side,
               res.category_snapshot, res.role_ref, res.people, res.months, res.billability_pct,
               res.unused_capacity_covered, res.original_cost_rate, res.original_price_rate, res.rate_source_ref,
               res.experience_snapshot, res.location_type, res.notes, res.rate_currency, res.cost_rate, res.price_rate
        FROM pt.scenario_resource AS res
        INNER JOIN #PsSnapshotBaseline AS psb ON psb.scenario_id = res.scenario_id
    )
    OR EXISTS (
        SELECT res.scenario_resource_id, res.scenario_id, res.source_draft_resource_id, res.delivery_side,
               res.category_snapshot, res.role_ref, res.people, res.months, res.billability_pct,
               res.unused_capacity_covered, res.original_cost_rate, res.original_price_rate, res.rate_source_ref,
               res.experience_snapshot, res.location_type, res.notes, res.rate_currency, res.cost_rate, res.price_rate
        FROM pt.scenario_resource AS res
        INNER JOIN #PsSnapshotBaseline AS psb ON psb.scenario_id = res.scenario_id
        EXCEPT
        SELECT scenario_resource_id, scenario_id, source_draft_resource_id, delivery_side, category_snapshot, role_ref,
               people, months, billability_pct, unused_capacity_covered, original_cost_rate, original_price_rate,
               rate_source_ref, experience_snapshot, location_type, notes, rate_currency, cost_rate, price_rate
        FROM #ResBaseline
    )
        THROW 59225, N'Post-update failed: scenario_resource baseline changed in target scope', 1;

    IF EXISTS (
        SELECT scenario_cost_id, scenario_id, cost_type_id, quantity, unit_cost, months FROM #SacBaseline
        EXCEPT
        SELECT sac.scenario_cost_id, sac.scenario_id, sac.cost_type_id, sac.quantity, sac.unit_cost, sac.months
        FROM pt.scenario_additional_cost AS sac
        INNER JOIN #PsSnapshotBaseline AS psb ON psb.scenario_id = sac.scenario_id
    )
    OR EXISTS (
        SELECT sac.scenario_cost_id, sac.scenario_id, sac.cost_type_id, sac.quantity, sac.unit_cost, sac.months
        FROM pt.scenario_additional_cost AS sac
        INNER JOIN #PsSnapshotBaseline AS psb ON psb.scenario_id = sac.scenario_id
        EXCEPT
        SELECT scenario_cost_id, scenario_id, cost_type_id, quantity, unit_cost, months FROM #SacBaseline
    )
        THROW 59226, N'Post-update failed: scenario_additional_cost baseline changed in target scope', 1;

    IF EXISTS (
        SELECT * FROM #PvBaseline
        EXCEPT
        SELECT pv.*
        FROM pt.pricing_version AS pv
        INNER JOIN @LockedTargets AS lt ON lt.case_id = pv.case_id
    )
    OR EXISTS (
        SELECT pv.*
        FROM pt.pricing_version AS pv
        INNER JOIN @LockedTargets AS lt ON lt.case_id = pv.case_id
        EXCEPT
        SELECT * FROM #PvBaseline
    )
        THROW 59227, N'Post-update failed: pricing_version baseline changed in target scope', 1;

    IF EXISTS (
        SELECT * FROM #VfrBaseline
        EXCEPT
        SELECT vfr.*
        FROM pt.version_financial_result AS vfr
        INNER JOIN #PvBaseline AS pb ON pb.version_id = vfr.version_id
    )
    OR EXISTS (
        SELECT vfr.*
        FROM pt.version_financial_result AS vfr
        INNER JOIN #PvBaseline AS pb ON pb.version_id = vfr.version_id
        EXCEPT
        SELECT * FROM #VfrBaseline
    )
        THROW 59228, N'Post-update failed: version_financial_result baseline changed in target scope', 1;

    IF OBJECT_ID(N'tempdb..#VrBaseline') IS NOT NULL
    AND (
        EXISTS (
            SELECT * FROM #VrBaseline
            EXCEPT
            SELECT vr.*
            FROM pt.version_resource AS vr
            INNER JOIN #PvBaseline AS pb ON pb.version_id = vr.version_id
        )
        OR EXISTS (
            SELECT vr.*
            FROM pt.version_resource AS vr
            INNER JOIN #PvBaseline AS pb ON pb.version_id = vr.version_id
            EXCEPT
            SELECT * FROM #VrBaseline
        )
    )
        THROW 59234, N'Post-update failed: version_resource baseline changed in target scope', 1;

    IF OBJECT_ID(N'tempdb..#VacBaseline') IS NOT NULL
    AND (
        EXISTS (
            SELECT * FROM #VacBaseline
            EXCEPT
            SELECT vac.*
            FROM pt.version_additional_cost AS vac
            INNER JOIN #PvBaseline AS pb ON pb.version_id = vac.version_id
        )
        OR EXISTS (
            SELECT vac.*
            FROM pt.version_additional_cost AS vac
            INNER JOIN #PvBaseline AS pb ON pb.version_id = vac.version_id
            EXCEPT
            SELECT * FROM #VacBaseline
        )
    )
        THROW 59235, N'Post-update failed: version_additional_cost baseline changed in target scope', 1;

    IF @HasVersionCola = 1
    AND OBJECT_ID(N'tempdb..#VcBaseline') IS NOT NULL
    AND (
        EXISTS (
            SELECT * FROM #VcBaseline
            EXCEPT
            SELECT vc.*
            FROM pt.version_cola AS vc
            INNER JOIN #PvBaseline AS pb ON pb.version_id = vc.version_id
        )
        OR EXISTS (
            SELECT vc.*
            FROM pt.version_cola AS vc
            INNER JOIN #PvBaseline AS pb ON pb.version_id = vc.version_id
            EXCEPT
            SELECT * FROM #VcBaseline
        )
    )
        THROW 59236, N'Post-update failed: version_cola baseline changed in target scope', 1;

    IF @HasVersionProvisionalResult = 1
    AND OBJECT_ID(N'tempdb..#VprBaseline') IS NOT NULL
    AND (
        EXISTS (
            SELECT * FROM #VprBaseline
            EXCEPT
            SELECT vpr.*
            FROM pt.version_provisional_result AS vpr
            INNER JOIN #PvBaseline AS pb ON pb.version_id = vpr.version_id
        )
        OR EXISTS (
            SELECT vpr.*
            FROM pt.version_provisional_result AS vpr
            INNER JOIN #PvBaseline AS pb ON pb.version_id = vpr.version_id
            EXCEPT
            SELECT * FROM #VprBaseline
        )
    )
        THROW 59237, N'Post-update failed: version_provisional_result baseline changed in target scope', 1;

    IF EXISTS (
        SELECT approval_request_id, version_id, governance_version_id, status, submitted_at, requested_by, route_snapshot
        FROM #ArBaseline
        EXCEPT
        SELECT ar.approval_request_id, ar.version_id, ar.governance_version_id, ar.status, ar.submitted_at,
               ar.requested_by, ar.route_snapshot
        FROM pt.approval_request AS ar
        INNER JOIN #PvBaseline AS pb ON pb.version_id = ar.version_id
    )
    OR EXISTS (
        SELECT ar.approval_request_id, ar.version_id, ar.governance_version_id, ar.status, ar.submitted_at,
               ar.requested_by, ar.route_snapshot
        FROM pt.approval_request AS ar
        INNER JOIN #PvBaseline AS pb ON pb.version_id = ar.version_id
        EXCEPT
        SELECT approval_request_id, version_id, governance_version_id, status, submitted_at, requested_by, route_snapshot
        FROM #ArBaseline
    )
        THROW 59229, N'Post-update failed: approval_request baseline changed in target scope', 1;

    IF EXISTS (
        SELECT step_id, approval_request_id, reviewer_role_key, reviewer_user_id, sequence_number, status
        FROM #AsBaseline
        EXCEPT
        SELECT s.step_id, s.approval_request_id, s.reviewer_role_key, s.reviewer_user_id, s.sequence_number, s.status
        FROM pt.approval_step AS s
        INNER JOIN #ArBaseline AS arb ON arb.approval_request_id = s.approval_request_id
    )
    OR EXISTS (
        SELECT s.step_id, s.approval_request_id, s.reviewer_role_key, s.reviewer_user_id, s.sequence_number, s.status
        FROM pt.approval_step AS s
        INNER JOIN #ArBaseline AS arb ON arb.approval_request_id = s.approval_request_id
        EXCEPT
        SELECT step_id, approval_request_id, reviewer_role_key, reviewer_user_id, sequence_number, status
        FROM #AsBaseline
    )
        THROW 59230, N'Post-update failed: approval_step baseline changed in target scope', 1;

    IF OBJECT_ID(N'pt.approval_decision', N'U') IS NOT NULL
    AND (
        EXISTS (
            SELECT decision_id, step_id, actor_user_id, decision, comments, decided_at
            FROM #AdBaseline
            EXCEPT
            SELECT d.decision_id, d.step_id, d.actor_user_id, d.decision, d.comments, d.decided_at
            FROM pt.approval_decision AS d
            INNER JOIN #AsBaseline AS ast ON ast.step_id = d.step_id
        )
        OR EXISTS (
            SELECT d.decision_id, d.step_id, d.actor_user_id, d.decision, d.comments, d.decided_at
            FROM pt.approval_decision AS d
            INNER JOIN #AsBaseline AS ast ON ast.step_id = d.step_id
            EXCEPT
            SELECT decision_id, step_id, actor_user_id, decision, comments, decided_at
            FROM #AdBaseline
        )
    )
        THROW 59231, N'Post-update failed: approval_decision baseline changed in target scope', 1;

    IF EXISTS (
        SELECT pp.proposal_number
        FROM @PreservedPopulated AS pp
        LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = pp.proposal_number
        WHERE pc.case_id IS NULL
           OR pc.prior_sow_weekly_hours IS NULL
           OR pc.actual_weekly_hours IS NULL
           OR pc.prior_sow_weekly_hours <> pp.prior_sow_weekly_hours
           OR pc.actual_weekly_hours <> pp.actual_weekly_hours
    )
        THROW 59233, N'Preserved Draft-scope utilization (0003, 0006, 0009) changed before commit — rolling back', 1;

    IF @Execute = 0
    BEGIN
        ROLLBACK TRANSACTION;
        SELECT
            N'DRY_RUN_ROLLED_BACK' AS execution_status,
            @RowsUpdated AS rows_tested,
            @@TRANCOUNT AS open_tran_count;
        SELECT
            d.proposal_number,
            pc.prior_sow_weekly_hours,
            pc.actual_weekly_hours,
            pc.contract_end_date,
            pc.case_status
        FROM @DemoUtilization AS d
        LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = d.proposal_number
        ORDER BY d.proposal_number;
        PRINT N'Transactional dry-run complete — all guards passed; changes rolled back.';
    END
    ELSE
    BEGIN
        COMMIT TRANSACTION;
        PRINT N'SYNTHETIC utilization apply committed for submitted scope (0012, 0015) — pt.pricing_case only.';
    END
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
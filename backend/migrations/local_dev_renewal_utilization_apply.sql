/*
  local_dev_renewal_utilization_apply.sql — PriceTrack_Dev only.

  Initial apply scope: PT5A-2026-0003, 0006, 0009 (Draft + Editable working draft).
  PT5A-2026-0012 and 0015 are excluded (Submitted — SUBMITTED_INTENTIONALLY_EXCLUDED).

  Eligibility rules mirror local_dev_renewal_utilization_preview.sql and _verify.sql.

  @ConfirmApply = 0, @Execute = 0 — eligibility preview only (no transaction).
  @ConfirmApply = 1, @Execute = 0 — transactional dry-run (UPDATE + checks, then ROLLBACK).
  @ConfirmApply = 1, @Execute = 1 — commit when all guards pass.

  @AcknowledgePricingCaseTriggers must be 1 when @ConfirmApply = 1 and any enabled non-system
  trigger exists on pt.pricing_case (after reviewing trigger list).
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59001, N'Wrong database — run against PriceTrack_Dev only', 1;

IF @@TRANCOUNT > 0
    THROW 59002, N'Open transaction detected — resolve before running apply', 1;

DECLARE @ConfirmApply bit = 0;
DECLARE @Execute bit = 0;
DECLARE @AcknowledgePricingCaseTriggers bit = 0;

IF OBJECT_ID(N'[sandbox_project-track].dbo.salesforce_opportunities', N'U') IS NULL
    THROW 59003, N'sandbox_project-track.dbo.salesforce_opportunities not visible', 1;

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

/* --- Five-demo pricing_case + Salesforce uniqueness (LEFT JOIN — missing rows visible) --- */
PRINT N'=== Five-demo proposal / Salesforce match counts (expect 1 / 1 each) ===';
SELECT
    d.proposal_number,
    COUNT_BIG(DISTINCT pc.case_id) AS pricing_case_rows,
    COUNT_BIG(DISTINCT CONVERT(nvarchar(4000), sf.[Opportunity ID])) AS salesforce_match_rows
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
    THROW 59010, N'Each demo proposal must match exactly one pricing_case row', 1;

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
    THROW 59011, N'Each demo proposal must match exactly one Salesforce opportunity row', 1;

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
    THROW 59012, N'All five demo proposals must classify as Renewal per Salesforce mapping rules', 1;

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
    THROW 59013, N'Ambiguous Salesforce opportunity match — duplicate normalized opp_id among five demos', 1;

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
    THROW 59014, N'Active INSTEAD OF non-system trigger on pt.pricing_case — resolve before apply', 1;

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
INNER JOIN @InitialApplyScope AS ia ON ia.proposal_number = d.proposal_number
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = d.proposal_number
INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
INNER JOIN [sandbox_project-track].dbo.salesforce_opportunities AS sf
    ON UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity ID]))), N''))
     = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
WHERE pc.case_status = N'Draft'
  AND wd.draft_status = N'Editable'
  AND CASE LOWER(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity Type]))))
        WHEN N'renewal' THEN N'Renewal'
        WHEN N'existing renewal' THEN N'Renewal'
        ELSE N'OTHER'
    END = N'Renewal'
  AND pc.prior_sow_weekly_hours IS NULL
  AND pc.actual_weekly_hours IS NULL
  AND NOT EXISTS (
      SELECT 1
      FROM pt.pricing_version AS pv
      WHERE pv.case_id = pc.case_id AND pv.version_status IN (N'Submitted', N'Approved')
  )
  AND NOT EXISTS (
      SELECT 1
      FROM pt.approval_request AS ar
      INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
      WHERE pv.case_id = pc.case_id AND ar.status = N'Pending'
  );

DECLARE @EligibleTargetCount int = (SELECT COUNT(*) FROM @Targets);
DECLARE @ExpectedTargetCount int = 3;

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
    THROW 59015, N'Set @AcknowledgePricingCaseTriggers = 1 after reviewing enabled non-system pt.pricing_case triggers', 1;

IF @EligibleTargetCount <> @ExpectedTargetCount
    THROW 59004, N'Eligible target count does not equal expected initial apply scope (3)', 1;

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
        THROW 59016, N'TXN GUARD FAILED: enabled INSTEAD OF trigger on pt.pricing_case', 1;

    DECLARE @LockedTargets TABLE (
        case_id uniqueidentifier NOT NULL PRIMARY KEY,
        proposal_number nvarchar(64) NOT NULL,
        prior_sow_weekly_hours decimal(18, 4) NOT NULL,
        actual_weekly_hours decimal(18, 4) NOT NULL,
        contract_end_date_baseline date NULL
    );

    INSERT INTO @LockedTargets (case_id, proposal_number, prior_sow_weekly_hours, actual_weekly_hours, contract_end_date_baseline)
    SELECT t.case_id, t.proposal_number, t.prior_sow_weekly_hours, t.actual_weekly_hours, t.contract_end_date_baseline
    FROM @Targets AS t
    INNER JOIN pt.pricing_case AS pc WITH (UPDLOCK, HOLDLOCK) ON pc.case_id = t.case_id
    INNER JOIN pt.working_draft AS wd WITH (UPDLOCK, HOLDLOCK) ON wd.case_id = pc.case_id
    INNER JOIN [sandbox_project-track].dbo.salesforce_opportunities AS sf
        ON UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity ID]))), N''))
         = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
    WHERE pc.case_status = N'Draft'
      AND wd.draft_status = N'Editable'
      AND CASE LOWER(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity Type]))))
            WHEN N'renewal' THEN N'Renewal'
            WHEN N'existing renewal' THEN N'Renewal'
            ELSE N'OTHER'
        END = N'Renewal'
      AND pc.prior_sow_weekly_hours IS NULL
      AND pc.actual_weekly_hours IS NULL
      AND NOT EXISTS (
          SELECT 1
          FROM pt.pricing_version AS pv
          WHERE pv.case_id = pc.case_id AND pv.version_status IN (N'Submitted', N'Approved')
      )
      AND NOT EXISTS (
          SELECT 1
          FROM pt.approval_request AS ar
          INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
          WHERE pv.case_id = pc.case_id AND ar.status = N'Pending'
      );

    IF (SELECT COUNT(*) FROM @LockedTargets) <> @ExpectedTargetCount
        THROW 59005, N'Locked eligible count mismatch inside transaction', 1;

    /* --- Pre-update baselines (scoped to @LockedTargets case_id only) --- */
    DECLARE @WdBaseline TABLE (
        case_id uniqueidentifier NOT NULL PRIMARY KEY,
        draft_id uniqueidentifier NOT NULL,
        draft_status nvarchar(32) NOT NULL,
        vertical nvarchar(128) NULL,
        currency_code nvarchar(8) NULL,
        hours_per_month decimal(10, 4) NULL,
        bench_loading_pct decimal(9, 6) NULL,
        discount_pct decimal(11, 6) NULL,
        calculation_revision nvarchar(64) NULL,
        applied_scenario_id uniqueidentifier NULL,
        saved_at datetime2(3) NULL,
        saved_by uniqueidentifier NULL,
        saved_revision nvarchar(128) NULL
    );
    INSERT INTO @WdBaseline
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

    DECLARE @DrBaseline TABLE (
        draft_resource_id uniqueidentifier NOT NULL PRIMARY KEY,
        draft_id uniqueidentifier NOT NULL,
        case_id uniqueidentifier NOT NULL,
        delivery_side nvarchar(32) NOT NULL,
        category_snapshot nvarchar(128) NULL,
        role_ref nvarchar(128) NULL,
        experience_snapshot nvarchar(128) NULL,
        location_type nvarchar(24) NULL,
        people decimal(18, 4) NULL,
        months decimal(18, 4) NULL,
        billability_pct decimal(11, 6) NULL,
        unused_capacity_covered bit NOT NULL,
        original_cost_rate decimal(19, 4) NULL,
        original_price_rate decimal(19, 4) NULL,
        effective_cost_rate decimal(19, 4) NULL,
        effective_price_rate decimal(19, 4) NULL,
        rate_source_ref nvarchar(256) NULL,
        rate_currency nchar(3) NULL,
        notes nvarchar(1000) NULL
    );
    INSERT INTO @DrBaseline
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
    INNER JOIN @WdBaseline AS wb ON wb.draft_id = dr.draft_id;

    DECLARE @DacBaseline TABLE (
        draft_cost_id uniqueidentifier NOT NULL PRIMARY KEY,
        draft_id uniqueidentifier NOT NULL,
        case_id uniqueidentifier NOT NULL,
        cost_type_id uniqueidentifier NOT NULL,
        committed_quantity decimal(18, 4) NULL,
        committed_unit_cost decimal(19, 4) NULL,
        committed_months decimal(18, 4) NULL,
        committed_total_cost decimal(19, 4) NULL,
        saved_by uniqueidentifier NULL,
        saved_at datetime2(3) NULL
    );
    INSERT INTO @DacBaseline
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
    INNER JOIN @WdBaseline AS wb ON wb.draft_id = dac.draft_id;

    DECLARE @PsSnapshotBaseline TABLE (
        scenario_id uniqueidentifier NOT NULL PRIMARY KEY,
        case_id uniqueidentifier NOT NULL,
        draft_id uniqueidentifier NOT NULL,
        scenario_name nvarchar(160) NOT NULL,
        scenario_kind nvarchar(32) NOT NULL,
        input_fingerprint nvarchar(128) NOT NULL,
        created_by uniqueidentifier NOT NULL,
        created_at datetime2(3) NOT NULL,
        deleted_at datetime2(3) NULL,
        captured_draft_revision nvarchar(128) NULL,
        snapshot_contract_version int NULL
    );
    INSERT INTO @PsSnapshotBaseline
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

    DECLARE @SrBaseline TABLE (
        scenario_id uniqueidentifier NOT NULL PRIMARY KEY,
        hours_per_month decimal(18, 4) NULL,
        bench_loading_pct decimal(11, 6) NULL,
        discount_pct decimal(11, 6) NULL,
        currency_code nvarchar(3) NULL,
        calculation_revision nvarchar(64) NULL,
        total_cost decimal(19, 4) NULL,
        total_revenue decimal(19, 4) NULL,
        cm_pct decimal(11, 6) NULL,
        projected_gm_pct decimal(11, 6) NULL,
        calculated_at datetime2(3) NULL,
        is_renewal_snapshot bit NULL,
        cola_fraction_snapshot decimal(19, 6) NULL,
        project_vertical_snapshot nvarchar(128) NULL,
        onshore_gm_ratio_snapshot decimal(19, 6) NULL,
        offshore_gm_ratio_snapshot decimal(19, 6) NULL,
        overall_gm_ratio_snapshot decimal(19, 6) NULL
    );
    INSERT INTO @SrBaseline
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
    INNER JOIN @PsSnapshotBaseline AS psb ON psb.scenario_id = sr.scenario_id;

    DECLARE @ResBaseline TABLE (
        scenario_resource_id uniqueidentifier NOT NULL PRIMARY KEY,
        scenario_id uniqueidentifier NOT NULL,
        source_draft_resource_id uniqueidentifier NULL,
        delivery_side nvarchar(32) NOT NULL,
        category_snapshot nvarchar(128) NULL,
        role_ref nvarchar(128) NULL,
        people decimal(18, 4) NULL,
        months decimal(18, 4) NULL,
        billability_pct decimal(11, 6) NULL,
        unused_capacity_covered bit NOT NULL,
        original_cost_rate decimal(19, 4) NULL,
        original_price_rate decimal(19, 4) NULL,
        rate_source_ref nvarchar(256) NULL,
        experience_snapshot nvarchar(128) NULL,
        location_type nvarchar(24) NULL,
        notes nvarchar(1000) NULL,
        rate_currency nchar(3) NULL,
        cost_rate decimal(19, 4) NULL,
        price_rate decimal(19, 4) NULL
    );
    INSERT INTO @ResBaseline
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
    INNER JOIN @PsSnapshotBaseline AS psb ON psb.scenario_id = res.scenario_id;

    DECLARE @SacBaseline TABLE (
        scenario_cost_id uniqueidentifier NOT NULL PRIMARY KEY,
        scenario_id uniqueidentifier NOT NULL,
        cost_type_id uniqueidentifier NOT NULL,
        quantity decimal(18, 4) NULL,
        unit_cost decimal(19, 4) NULL,
        months decimal(18, 4) NULL
    );
    INSERT INTO @SacBaseline
    SELECT sac.scenario_cost_id, sac.scenario_id, sac.cost_type_id, sac.quantity, sac.unit_cost, sac.months
    FROM pt.scenario_additional_cost AS sac WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @PsSnapshotBaseline AS psb ON psb.scenario_id = sac.scenario_id;

    DECLARE @PvBaseline TABLE (
        version_id uniqueidentifier NOT NULL PRIMARY KEY,
        case_id uniqueidentifier NOT NULL,
        version_number int NOT NULL,
        version_status nvarchar(32) NOT NULL,
        captured_at datetime2(3) NULL,
        captured_by uniqueidentifier NULL,
        source_draft_id uniqueidentifier NULL,
        captured_draft_revision nvarchar(128) NULL,
        submitted_at datetime2(3) NULL,
        submitted_by uniqueidentifier NULL,
        governance_version_id uniqueidentifier NULL
    );
    INSERT INTO @PvBaseline
    SELECT
        pv.version_id,
        pv.case_id,
        pv.version_number,
        pv.version_status,
        pv.captured_at,
        pv.captured_by,
        pv.source_draft_id,
        pv.captured_draft_revision,
        pv.submitted_at,
        pv.submitted_by,
        pv.governance_version_id
    FROM pt.pricing_version AS pv WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @LockedTargets AS lt ON lt.case_id = pv.case_id;

    DECLARE @VfrBaseline TABLE (
        version_id uniqueidentifier NOT NULL PRIMARY KEY,
        onshore_cost decimal(19, 4) NULL,
        offshore_cost decimal(19, 4) NULL,
        bench_cost decimal(19, 4) NULL,
        additional_cost decimal(19, 4) NULL,
        ip_product_cost decimal(19, 4) NULL,
        ip_product_revenue decimal(19, 4) NULL,
        total_cost decimal(19, 4) NULL,
        total_revenue decimal(19, 4) NULL,
        cm_pct decimal(11, 6) NULL,
        projected_onshore_gm_pct decimal(11, 6) NULL,
        projected_offshore_gm_pct decimal(11, 6) NULL,
        total_projected_gm_pct decimal(11, 6) NULL,
        calculator_revision nvarchar(64) NULL,
        calculated_at datetime2(3) NULL
    );
    INSERT INTO @VfrBaseline
    SELECT
        vfr.version_id,
        vfr.onshore_cost,
        vfr.offshore_cost,
        vfr.bench_cost,
        vfr.additional_cost,
        vfr.ip_product_cost,
        vfr.ip_product_revenue,
        vfr.total_cost,
        vfr.total_revenue,
        vfr.cm_pct,
        vfr.projected_onshore_gm_pct,
        vfr.projected_offshore_gm_pct,
        vfr.total_projected_gm_pct,
        vfr.calculator_revision,
        vfr.calculated_at
    FROM pt.version_financial_result AS vfr WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @PvBaseline AS pb ON pb.version_id = vfr.version_id;

    DECLARE @ArBaseline TABLE (
        approval_request_id uniqueidentifier NOT NULL PRIMARY KEY,
        version_id uniqueidentifier NOT NULL,
        governance_version_id uniqueidentifier NOT NULL,
        status nvarchar(32) NOT NULL,
        submitted_at datetime2(3) NULL,
        requested_by uniqueidentifier NULL,
        route_snapshot nvarchar(max) NULL
    );
    INSERT INTO @ArBaseline
    SELECT
        ar.approval_request_id,
        ar.version_id,
        ar.governance_version_id,
        ar.status,
        ar.submitted_at,
        ar.requested_by,
        ar.route_snapshot
    FROM pt.approval_request AS ar WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @PvBaseline AS pb ON pb.version_id = ar.version_id;

    DECLARE @AsBaseline TABLE (
        step_id uniqueidentifier NOT NULL PRIMARY KEY,
        approval_request_id uniqueidentifier NOT NULL,
        reviewer_role_key nvarchar(64) NOT NULL,
        reviewer_user_id uniqueidentifier NULL,
        sequence_number int NOT NULL,
        status nvarchar(32) NOT NULL
    );
    INSERT INTO @AsBaseline
    SELECT
        s.step_id,
        s.approval_request_id,
        s.reviewer_role_key,
        s.reviewer_user_id,
        s.sequence_number,
        s.status
    FROM pt.approval_step AS s WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @ArBaseline AS arb ON arb.approval_request_id = s.approval_request_id;

    DECLARE @AdBaseline TABLE (
        decision_id uniqueidentifier NOT NULL PRIMARY KEY,
        step_id uniqueidentifier NOT NULL,
        actor_user_id uniqueidentifier NOT NULL,
        decision nvarchar(32) NOT NULL,
        comments nvarchar(2000) NULL,
        decided_at datetime2(3) NOT NULL
    );
    IF OBJECT_ID(N'pt.approval_decision', N'U') IS NOT NULL
    BEGIN
        INSERT INTO @AdBaseline
        SELECT d.decision_id, d.step_id, d.actor_user_id, d.decision, d.comments, d.decided_at
        FROM pt.approval_decision AS d WITH (UPDLOCK, HOLDLOCK)
        INNER JOIN @AsBaseline AS ast ON ast.step_id = d.step_id;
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
        THROW 59006, N'Updated row count mismatch', 1;

    IF EXISTS (
        SELECT 1
        FROM pt.pricing_case AS pc
        INNER JOIN @LockedTargets AS lt ON lt.case_id = pc.case_id
        WHERE pc.prior_sow_weekly_hours IS NULL
           OR pc.actual_weekly_hours IS NULL
           OR pc.prior_sow_weekly_hours <> lt.prior_sow_weekly_hours
           OR pc.actual_weekly_hours <> lt.actual_weekly_hours
    )
        THROW 59007, N'Post-update utilization values do not equal intended demo values', 1;

    IF EXISTS (
        SELECT 1
        FROM pt.pricing_case AS pc
        INNER JOIN @LockedTargets AS lt ON lt.case_id = pc.case_id
        WHERE (pc.contract_end_date IS NULL AND lt.contract_end_date_baseline IS NOT NULL)
           OR (pc.contract_end_date IS NOT NULL AND lt.contract_end_date_baseline IS NULL)
           OR pc.contract_end_date <> lt.contract_end_date_baseline
    )
        THROW 59008, N'contract_end_date changed — rolling back', 1;

    /* --- Post-update baseline comparison (scoped EXCEPT — target case_ids only) --- */
    IF EXISTS (
        SELECT case_id, draft_id, draft_status, vertical, currency_code, hours_per_month, bench_loading_pct,
               discount_pct, calculation_revision, applied_scenario_id, saved_at, saved_by, saved_revision
        FROM @WdBaseline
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
        FROM @WdBaseline
    )
        THROW 59020, N'Post-update failed: working_draft baseline changed in target scope', 1;

    IF EXISTS (
        SELECT draft_resource_id, draft_id, case_id, delivery_side, category_snapshot, role_ref,
               experience_snapshot, location_type, people, months, billability_pct, unused_capacity_covered,
               original_cost_rate, original_price_rate, effective_cost_rate, effective_price_rate,
               rate_source_ref, rate_currency, notes
        FROM @DrBaseline
        EXCEPT
        SELECT dr.draft_resource_id, dr.draft_id, wb.case_id, dr.delivery_side, dr.category_snapshot, dr.role_ref,
               dr.experience_snapshot, dr.location_type, dr.people, dr.months, dr.billability_pct,
               dr.unused_capacity_covered, dr.original_cost_rate, dr.original_price_rate, dr.effective_cost_rate,
               dr.effective_price_rate, dr.rate_source_ref, dr.rate_currency, dr.notes
        FROM pt.draft_resource AS dr
        INNER JOIN @WdBaseline AS wb ON wb.draft_id = dr.draft_id
    )
    OR EXISTS (
        SELECT dr.draft_resource_id, dr.draft_id, wb.case_id, dr.delivery_side, dr.category_snapshot, dr.role_ref,
               dr.experience_snapshot, dr.location_type, dr.people, dr.months, dr.billability_pct,
               dr.unused_capacity_covered, dr.original_cost_rate, dr.original_price_rate, dr.effective_cost_rate,
               dr.effective_price_rate, dr.rate_source_ref, dr.rate_currency, dr.notes
        FROM pt.draft_resource AS dr
        INNER JOIN @WdBaseline AS wb ON wb.draft_id = dr.draft_id
        EXCEPT
        SELECT draft_resource_id, draft_id, case_id, delivery_side, category_snapshot, role_ref,
               experience_snapshot, location_type, people, months, billability_pct, unused_capacity_covered,
               original_cost_rate, original_price_rate, effective_cost_rate, effective_price_rate,
               rate_source_ref, rate_currency, notes
        FROM @DrBaseline
    )
        THROW 59021, N'Post-update failed: draft_resource baseline changed in target scope', 1;

    IF EXISTS (
        SELECT draft_cost_id, draft_id, case_id, cost_type_id, committed_quantity, committed_unit_cost,
               committed_months, committed_total_cost, saved_by, saved_at
        FROM @DacBaseline
        EXCEPT
        SELECT dac.draft_cost_id, dac.draft_id, wb.case_id, dac.cost_type_id, dac.committed_quantity,
               dac.committed_unit_cost, dac.committed_months, dac.committed_total_cost, dac.saved_by, dac.saved_at
        FROM pt.draft_additional_cost AS dac
        INNER JOIN @WdBaseline AS wb ON wb.draft_id = dac.draft_id
    )
    OR EXISTS (
        SELECT dac.draft_cost_id, dac.draft_id, wb.case_id, dac.cost_type_id, dac.committed_quantity,
               dac.committed_unit_cost, dac.committed_months, dac.committed_total_cost, dac.saved_by, dac.saved_at
        FROM pt.draft_additional_cost AS dac
        INNER JOIN @WdBaseline AS wb ON wb.draft_id = dac.draft_id
        EXCEPT
        SELECT draft_cost_id, draft_id, case_id, cost_type_id, committed_quantity, committed_unit_cost,
               committed_months, committed_total_cost, saved_by, saved_at
        FROM @DacBaseline
    )
        THROW 59022, N'Post-update failed: draft_additional_cost baseline changed in target scope', 1;

    IF EXISTS (
        SELECT scenario_id, case_id, draft_id, scenario_name, scenario_kind, input_fingerprint,
               created_by, created_at, deleted_at, captured_draft_revision, snapshot_contract_version
        FROM @PsSnapshotBaseline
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
        FROM @PsSnapshotBaseline
    )
        THROW 59023, N'Post-update failed: pricing_scenario snapshot baseline changed in target scope', 1;

    IF EXISTS (
        SELECT scenario_id, hours_per_month, bench_loading_pct, discount_pct, currency_code, calculation_revision,
               total_cost, total_revenue, cm_pct, projected_gm_pct, calculated_at,
               is_renewal_snapshot, cola_fraction_snapshot, project_vertical_snapshot,
               onshore_gm_ratio_snapshot, offshore_gm_ratio_snapshot, overall_gm_ratio_snapshot
        FROM @SrBaseline
        EXCEPT
        SELECT sr.scenario_id, sr.hours_per_month, sr.bench_loading_pct, sr.discount_pct, sr.currency_code,
               sr.calculation_revision, sr.total_cost, sr.total_revenue, sr.cm_pct, sr.projected_gm_pct,
               sr.calculated_at, sr.is_renewal_snapshot, sr.cola_fraction_snapshot, sr.project_vertical_snapshot,
               sr.onshore_gm_ratio_snapshot, sr.offshore_gm_ratio_snapshot, sr.overall_gm_ratio_snapshot
        FROM pt.scenario_result AS sr
        INNER JOIN @PsSnapshotBaseline AS psb ON psb.scenario_id = sr.scenario_id
    )
    OR EXISTS (
        SELECT sr.scenario_id, sr.hours_per_month, sr.bench_loading_pct, sr.discount_pct, sr.currency_code,
               sr.calculation_revision, sr.total_cost, sr.total_revenue, sr.cm_pct, sr.projected_gm_pct,
               sr.calculated_at, sr.is_renewal_snapshot, sr.cola_fraction_snapshot, sr.project_vertical_snapshot,
               sr.onshore_gm_ratio_snapshot, sr.offshore_gm_ratio_snapshot, sr.overall_gm_ratio_snapshot
        FROM pt.scenario_result AS sr
        INNER JOIN @PsSnapshotBaseline AS psb ON psb.scenario_id = sr.scenario_id
        EXCEPT
        SELECT scenario_id, hours_per_month, bench_loading_pct, discount_pct, currency_code, calculation_revision,
               total_cost, total_revenue, cm_pct, projected_gm_pct, calculated_at,
               is_renewal_snapshot, cola_fraction_snapshot, project_vertical_snapshot,
               onshore_gm_ratio_snapshot, offshore_gm_ratio_snapshot, overall_gm_ratio_snapshot
        FROM @SrBaseline
    )
        THROW 59024, N'Post-update failed: scenario_result financial baseline changed in target scope', 1;

    IF EXISTS (
        SELECT scenario_resource_id, scenario_id, source_draft_resource_id, delivery_side, category_snapshot, role_ref,
               people, months, billability_pct, unused_capacity_covered, original_cost_rate, original_price_rate,
               rate_source_ref, experience_snapshot, location_type, notes, rate_currency, cost_rate, price_rate
        FROM @ResBaseline
        EXCEPT
        SELECT res.scenario_resource_id, res.scenario_id, res.source_draft_resource_id, res.delivery_side,
               res.category_snapshot, res.role_ref, res.people, res.months, res.billability_pct,
               res.unused_capacity_covered, res.original_cost_rate, res.original_price_rate, res.rate_source_ref,
               res.experience_snapshot, res.location_type, res.notes, res.rate_currency, res.cost_rate, res.price_rate
        FROM pt.scenario_resource AS res
        INNER JOIN @PsSnapshotBaseline AS psb ON psb.scenario_id = res.scenario_id
    )
    OR EXISTS (
        SELECT res.scenario_resource_id, res.scenario_id, res.source_draft_resource_id, res.delivery_side,
               res.category_snapshot, res.role_ref, res.people, res.months, res.billability_pct,
               res.unused_capacity_covered, res.original_cost_rate, res.original_price_rate, res.rate_source_ref,
               res.experience_snapshot, res.location_type, res.notes, res.rate_currency, res.cost_rate, res.price_rate
        FROM pt.scenario_resource AS res
        INNER JOIN @PsSnapshotBaseline AS psb ON psb.scenario_id = res.scenario_id
        EXCEPT
        SELECT scenario_resource_id, scenario_id, source_draft_resource_id, delivery_side, category_snapshot, role_ref,
               people, months, billability_pct, unused_capacity_covered, original_cost_rate, original_price_rate,
               rate_source_ref, experience_snapshot, location_type, notes, rate_currency, cost_rate, price_rate
        FROM @ResBaseline
    )
        THROW 59025, N'Post-update failed: scenario_resource baseline changed in target scope', 1;

    IF EXISTS (
        SELECT scenario_cost_id, scenario_id, cost_type_id, quantity, unit_cost, months FROM @SacBaseline
        EXCEPT
        SELECT sac.scenario_cost_id, sac.scenario_id, sac.cost_type_id, sac.quantity, sac.unit_cost, sac.months
        FROM pt.scenario_additional_cost AS sac
        INNER JOIN @PsSnapshotBaseline AS psb ON psb.scenario_id = sac.scenario_id
    )
    OR EXISTS (
        SELECT sac.scenario_cost_id, sac.scenario_id, sac.cost_type_id, sac.quantity, sac.unit_cost, sac.months
        FROM pt.scenario_additional_cost AS sac
        INNER JOIN @PsSnapshotBaseline AS psb ON psb.scenario_id = sac.scenario_id
        EXCEPT
        SELECT scenario_cost_id, scenario_id, cost_type_id, quantity, unit_cost, months FROM @SacBaseline
    )
        THROW 59026, N'Post-update failed: scenario_additional_cost baseline changed in target scope', 1;

    IF EXISTS (
        SELECT version_id, case_id, version_number, version_status, captured_at, captured_by, source_draft_id,
               captured_draft_revision, submitted_at, submitted_by, governance_version_id
        FROM @PvBaseline
        EXCEPT
        SELECT pv.version_id, pv.case_id, pv.version_number, pv.version_status, pv.captured_at, pv.captured_by,
               pv.source_draft_id, pv.captured_draft_revision, pv.submitted_at, pv.submitted_by, pv.governance_version_id
        FROM pt.pricing_version AS pv
        INNER JOIN @LockedTargets AS lt ON lt.case_id = pv.case_id
    )
    OR EXISTS (
        SELECT pv.version_id, pv.case_id, pv.version_number, pv.version_status, pv.captured_at, pv.captured_by,
               pv.source_draft_id, pv.captured_draft_revision, pv.submitted_at, pv.submitted_by, pv.governance_version_id
        FROM pt.pricing_version AS pv
        INNER JOIN @LockedTargets AS lt ON lt.case_id = pv.case_id
        EXCEPT
        SELECT version_id, case_id, version_number, version_status, captured_at, captured_by, source_draft_id,
               captured_draft_revision, submitted_at, submitted_by, governance_version_id
        FROM @PvBaseline
    )
        THROW 59027, N'Post-update failed: pricing_version baseline changed in target scope', 1;

    IF EXISTS (
        SELECT version_id, onshore_cost, offshore_cost, bench_cost, additional_cost, ip_product_cost, ip_product_revenue,
               total_cost, total_revenue, cm_pct, projected_onshore_gm_pct, projected_offshore_gm_pct,
               total_projected_gm_pct, calculator_revision, calculated_at
        FROM @VfrBaseline
        EXCEPT
        SELECT vfr.version_id, vfr.onshore_cost, vfr.offshore_cost, vfr.bench_cost, vfr.additional_cost,
               vfr.ip_product_cost, vfr.ip_product_revenue, vfr.total_cost, vfr.total_revenue, vfr.cm_pct,
               vfr.projected_onshore_gm_pct, vfr.projected_offshore_gm_pct, vfr.total_projected_gm_pct,
               vfr.calculator_revision, vfr.calculated_at
        FROM pt.version_financial_result AS vfr
        INNER JOIN @PvBaseline AS pb ON pb.version_id = vfr.version_id
    )
    OR EXISTS (
        SELECT vfr.version_id, vfr.onshore_cost, vfr.offshore_cost, vfr.bench_cost, vfr.additional_cost,
               vfr.ip_product_cost, vfr.ip_product_revenue, vfr.total_cost, vfr.total_revenue, vfr.cm_pct,
               vfr.projected_onshore_gm_pct, vfr.projected_offshore_gm_pct, vfr.total_projected_gm_pct,
               vfr.calculator_revision, vfr.calculated_at
        FROM pt.version_financial_result AS vfr
        INNER JOIN @PvBaseline AS pb ON pb.version_id = vfr.version_id
        EXCEPT
        SELECT version_id, onshore_cost, offshore_cost, bench_cost, additional_cost, ip_product_cost, ip_product_revenue,
               total_cost, total_revenue, cm_pct, projected_onshore_gm_pct, projected_offshore_gm_pct,
               total_projected_gm_pct, calculator_revision, calculated_at
        FROM @VfrBaseline
    )
        THROW 59028, N'Post-update failed: version_financial_result baseline changed in target scope', 1;

    IF EXISTS (
        SELECT approval_request_id, version_id, governance_version_id, status, submitted_at, requested_by, route_snapshot
        FROM @ArBaseline
        EXCEPT
        SELECT ar.approval_request_id, ar.version_id, ar.governance_version_id, ar.status, ar.submitted_at,
               ar.requested_by, ar.route_snapshot
        FROM pt.approval_request AS ar
        INNER JOIN @PvBaseline AS pb ON pb.version_id = ar.version_id
    )
    OR EXISTS (
        SELECT ar.approval_request_id, ar.version_id, ar.governance_version_id, ar.status, ar.submitted_at,
               ar.requested_by, ar.route_snapshot
        FROM pt.approval_request AS ar
        INNER JOIN @PvBaseline AS pb ON pb.version_id = ar.version_id
        EXCEPT
        SELECT approval_request_id, version_id, governance_version_id, status, submitted_at, requested_by, route_snapshot
        FROM @ArBaseline
    )
        THROW 59029, N'Post-update failed: approval_request baseline changed in target scope', 1;

    IF EXISTS (
        SELECT step_id, approval_request_id, reviewer_role_key, reviewer_user_id, sequence_number, status
        FROM @AsBaseline
        EXCEPT
        SELECT s.step_id, s.approval_request_id, s.reviewer_role_key, s.reviewer_user_id, s.sequence_number, s.status
        FROM pt.approval_step AS s
        INNER JOIN @ArBaseline AS arb ON arb.approval_request_id = s.approval_request_id
    )
    OR EXISTS (
        SELECT s.step_id, s.approval_request_id, s.reviewer_role_key, s.reviewer_user_id, s.sequence_number, s.status
        FROM pt.approval_step AS s
        INNER JOIN @ArBaseline AS arb ON arb.approval_request_id = s.approval_request_id
        EXCEPT
        SELECT step_id, approval_request_id, reviewer_role_key, reviewer_user_id, sequence_number, status
        FROM @AsBaseline
    )
        THROW 59030, N'Post-update failed: approval_step baseline changed in target scope', 1;

    IF OBJECT_ID(N'pt.approval_decision', N'U') IS NOT NULL
    AND (
        EXISTS (
            SELECT decision_id, step_id, actor_user_id, decision, comments, decided_at
            FROM @AdBaseline
            EXCEPT
            SELECT d.decision_id, d.step_id, d.actor_user_id, d.decision, d.comments, d.decided_at
            FROM pt.approval_decision AS d
            INNER JOIN @AsBaseline AS ast ON ast.step_id = d.step_id
        )
        OR EXISTS (
            SELECT d.decision_id, d.step_id, d.actor_user_id, d.decision, d.comments, d.decided_at
            FROM pt.approval_decision AS d
            INNER JOIN @AsBaseline AS ast ON ast.step_id = d.step_id
            EXCEPT
            SELECT decision_id, step_id, actor_user_id, decision, comments, decided_at
            FROM @AdBaseline
        )
    )
        THROW 59031, N'Post-update failed: approval_decision baseline changed in target scope', 1;

    IF @Execute = 0
    BEGIN
        ROLLBACK TRANSACTION;
        PRINT N'Transactional dry-run complete — all guards passed; changes rolled back.';
    END
    ELSE
    BEGIN
        COMMIT TRANSACTION;
        PRINT N'Utilization apply committed for initial Draft scope (0003, 0006, 0009).';
    END
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
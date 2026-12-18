/*
  local_dev_legacy_scenario_reclassify_apply.sql
  CONTROLLED APPLY — reclassify three pinned legacy Base rows to LegacyBase.

  Prerequisite: CK_scenario_kind permits LegacyBase (committed).

  @RepairOperatorUserId — active admin with pricing:admin:write (when seeded)
  @ConfirmApply = 1 after preview
  @Execute = 0 dry-run rollback (default); @Execute = 1 to COMMIT

  Cursor does not execute this script.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59621, N'This script must run on PriceTrack_Dev only.', 1;

IF @@TRANCOUNT > 0
    THROW 59622, N'Abort: an open transaction would interfere with this repair.', 1;

DECLARE @ConfirmApply bit = 0;
DECLARE @Execute bit = 0;
DECLARE @RepairOperatorUserId uniqueidentifier = NULL;
DECLARE @RepairReason nvarchar(512) = N'Reclassify incomplete legacy Base scenarios to LegacyBase (authorized local_dev repair)';
DECLARE @OperatorNote nvarchar(512) = N'local_dev_legacy_scenario_reclassify_apply';
DECLARE @PermAdminWrite nvarchar(96) = N'pricing:admin:write';
DECLARE @ExpectedTargetCount int = 3;
DECLARE @ExpectedLegacySavedCount int = 5;
DECLARE @ExpectedScenarioScopeCount int = 8;
DECLARE @NewScenarioKind nvarchar(32) = N'LegacyBase';
DECLARE @PriorScenarioKind nvarchar(32) = N'Base';

DECLARE @ProposalScope TABLE (proposal_number nvarchar(64) NOT NULL PRIMARY KEY);
INSERT INTO @ProposalScope (proposal_number) VALUES
    (N'PT5A-2026-0001'),
    (N'PT5A-2026-0002'),
    (N'PT5A-2026-0003'),
    (N'PT5A-2026-0011');

DECLARE @PinnedTargets TABLE (
    proposal_number nvarchar(64) NOT NULL,
    scenario_name nvarchar(160) NOT NULL,
    scenario_id uniqueidentifier NOT NULL PRIMARY KEY
);

INSERT INTO @PinnedTargets (proposal_number, scenario_name, scenario_id) VALUES
    (N'PT5A-2026-0001', N'Base example 1', N'37D97962-98B4-55B2-BB59-A4B95CD48C01'),
    (N'PT5A-2026-0002', N'Base example 2', N'BE30FC5C-A529-52AE-A7CA-6E2BEFAEE405'),
    (N'PT5A-2026-0003', N'Base example 3', N'550F74BD-00D1-5329-AD75-B9D782A06FFF');

/* --- Preflight --- */
IF @ConfirmApply <> 1
    THROW 59625, N'Set @ConfirmApply = 1 after preview.', 1;

IF @RepairOperatorUserId IS NULL
    THROW 59626, N'Set @RepairOperatorUserId to an active authorized repair operator.', 1;

DECLARE @KindCheck nvarchar(max) = (
    SELECT cc.definition FROM sys.check_constraints AS cc
    WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_scenario') AND cc.name = N'CK_scenario_kind'
);

IF @KindCheck IS NULL OR @KindCheck NOT LIKE N'%LegacyBase%'
    THROW 59624, N'CK_scenario_kind must permit LegacyBase.', 1;

DECLARE @AdminWriteSeeded bit = CASE
    WHEN EXISTS (SELECT 1 FROM dbo.access_permission WHERE permission_key = @PermAdminWrite) THEN 1
    ELSE 0
END;

IF NOT EXISTS (SELECT 1 FROM dbo.auth_users WHERE id = @RepairOperatorUserId AND status = N'active')
    THROW 59627, N'GUARD FAILED: Repair operator inactive.', 1;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.user_roles AS ur
    INNER JOIN dbo.access_role AS ar ON ar.role_key = ur.role AND ar.is_active = 1
    WHERE ur.user_id = @RepairOperatorUserId AND ur.is_active = 1 AND ur.role = N'admin'
)
    THROW 59628, N'GUARD FAILED: Repair operator admin role.', 1;

IF @AdminWriteSeeded = 1 AND NOT EXISTS (
    SELECT 1
    FROM dbo.user_roles AS ur
    INNER JOIN dbo.access_role AS ar ON ar.role_key = ur.role AND ar.is_active = 1
    INNER JOIN dbo.access_role_permission AS rp ON rp.role_key = ar.role_key AND rp.permission_key = @PermAdminWrite
    WHERE ur.user_id = @RepairOperatorUserId AND ur.is_active = 1
)
    THROW 59629, N'GUARD FAILED: Repair operator pricing:admin:write grant.', 1;

DECLARE @CaseScope TABLE (
    proposal_number nvarchar(64) NOT NULL,
    case_id uniqueidentifier NOT NULL PRIMARY KEY
);

INSERT INTO @CaseScope (proposal_number, case_id)
SELECT ps.proposal_number, pc.case_id
FROM @ProposalScope AS ps
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = ps.proposal_number;

IF (SELECT COUNT(*) FROM @CaseScope) <> (SELECT COUNT(*) FROM @ProposalScope)
    THROW 59630, N'GUARD FAILED: proposal scope case resolution.', 1;

DECLARE @Targets TABLE (
    proposal_number nvarchar(64) NOT NULL,
    scenario_id uniqueidentifier NOT NULL PRIMARY KEY,
    case_id uniqueidentifier NOT NULL,
    scenario_name nvarchar(160) NOT NULL
);

INSERT INTO @Targets (proposal_number, scenario_id, case_id, scenario_name)
SELECT pt.proposal_number, pt.scenario_id, ps.case_id, ps.scenario_name
FROM @PinnedTargets AS pt
INNER JOIN pt.pricing_scenario AS ps ON ps.scenario_id = pt.scenario_id
INNER JOIN pt.pricing_case AS pc ON pc.case_id = ps.case_id AND pc.proposal_number = pt.proposal_number
WHERE ps.scenario_name = pt.scenario_name
  AND ps.scenario_kind = @PriorScenarioKind
  AND ps.snapshot_contract_version IS NULL
  AND ps.captured_draft_revision IS NULL
  AND ps.deleted_at IS NULL;

IF (SELECT COUNT(*) FROM @Targets) <> @ExpectedTargetCount
    THROW 59631, N'GUARD FAILED: Pinned target eligibility failed.', 1;

IF (
    SELECT COUNT(*)
    FROM pt.pricing_scenario AS ps
    INNER JOIN @CaseScope AS cs ON cs.case_id = ps.case_id
    WHERE ps.scenario_kind = N'Saved'
      AND ps.deleted_at IS NULL
) <> @ExpectedLegacySavedCount
    THROW 59633, N'GUARD FAILED: Expected exactly 5 legacy Saved scenarios.', 1;

IF (
    SELECT COUNT(*)
    FROM pt.pricing_scenario AS ps
    INNER JOIN @CaseScope AS cs ON cs.case_id = ps.case_id
    WHERE ps.scenario_kind = @PriorScenarioKind
      AND ps.deleted_at IS NULL
) <> @ExpectedTargetCount
    THROW 59633, N'GUARD FAILED: Expected exactly 3 Base scenarios in scope.', 1;

IF (
    SELECT COUNT(*)
    FROM pt.pricing_scenario AS ps
    INNER JOIN @CaseScope AS cs ON cs.case_id = ps.case_id
    WHERE ps.deleted_at IS NULL
) <> @ExpectedScenarioScopeCount
    THROW 59633, N'GUARD FAILED: Expected exactly 8 scenario headers in scope.', 1;

IF (
    SELECT COUNT(*)
    FROM pt.pricing_scenario AS ps
    INNER JOIN @CaseScope AS cs ON cs.case_id = ps.case_id
    WHERE ps.scenario_kind = @NewScenarioKind
      AND ps.deleted_at IS NULL
) <> 0
    THROW 59633, N'GUARD FAILED: LegacyBase rows already present before apply.', 1;

DECLARE @Case0001 uniqueidentifier = (
    SELECT case_id FROM @CaseScope WHERE proposal_number = N'PT5A-2026-0001'
);

IF NOT EXISTS (
    SELECT 1
    FROM pt.pricing_version AS pv
    INNER JOIN pt.version_financial_result AS vfr ON vfr.version_id = pv.version_id
    WHERE pv.case_id = @Case0001 AND pv.version_number = 2
      AND vfr.total_revenue = CAST(1859160.0000 AS decimal(19, 4))
      AND vfr.total_cost = CAST(1134604.6000 AS decimal(19, 4))
      AND vfr.cm_pct = CAST(0.389722 AS decimal(11, 6))
      AND vfr.total_projected_gm_pct = CAST(0.318162 AS decimal(11, 6))
)
    THROW 59649, N'GUARD FAILED: PT5A-0001 V2 official financial baseline mismatch.', 1;

IF NOT EXISTS (
    SELECT 1
    FROM pt.pricing_version AS pv
    INNER JOIN pt.version_financial_result AS vfr ON vfr.version_id = pv.version_id
    WHERE pv.case_id = @Case0001 AND pv.version_number = 3
      AND vfr.total_revenue = CAST(3142056.0000 AS decimal(19, 4))
      AND vfr.total_cost = CAST(2016892.6000 AS decimal(19, 4))
      AND vfr.cm_pct = CAST(0.358098 AS decimal(11, 6))
      AND vfr.total_projected_gm_pct = CAST(0.292345 AS decimal(11, 6))
)
    THROW 59650, N'GUARD FAILED: PT5A-0001 V3 official financial baseline mismatch.', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    IF NOT EXISTS (SELECT 1 FROM dbo.auth_users WHERE id = @RepairOperatorUserId AND status = N'active')
        THROW 59635, N'TXN GUARD FAILED: repair operator inactive.', 1;

    IF NOT EXISTS (
        SELECT 1
        FROM dbo.user_roles AS ur
        INNER JOIN dbo.access_role AS ar ON ar.role_key = ur.role AND ar.is_active = 1
        WHERE ur.user_id = @RepairOperatorUserId AND ur.is_active = 1 AND ur.role = N'admin'
    )
        THROW 59635, N'TXN GUARD FAILED: repair operator admin role.', 1;

    IF @AdminWriteSeeded = 1 AND NOT EXISTS (
        SELECT 1
        FROM dbo.user_roles AS ur
        INNER JOIN dbo.access_role AS ar ON ar.role_key = ur.role AND ar.is_active = 1
        INNER JOIN dbo.access_role_permission AS rp ON rp.role_key = ar.role_key AND rp.permission_key = @PermAdminWrite
        WHERE ur.user_id = @RepairOperatorUserId AND ur.is_active = 1
    )
        THROW 59635, N'TXN GUARD FAILED: repair operator pricing:admin:write grant.', 1;

    IF (SELECT COUNT(*) FROM @Targets AS t
        INNER JOIN pt.pricing_scenario AS ps WITH (UPDLOCK, HOLDLOCK) ON ps.scenario_id = t.scenario_id
        WHERE ps.scenario_kind = @PriorScenarioKind AND ps.deleted_at IS NULL) <> @ExpectedTargetCount
        THROW 59634, N'TXN GUARD FAILED: target row count under lock.', 1;

    DECLARE @PsBaseline TABLE (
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

    INSERT INTO @PsBaseline
    SELECT ps.scenario_id, ps.case_id, ps.draft_id, ps.scenario_name, ps.scenario_kind,
           ps.input_fingerprint, ps.created_by, ps.created_at, ps.deleted_at,
           ps.captured_draft_revision, ps.snapshot_contract_version
    FROM pt.pricing_scenario AS ps WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @Targets AS t ON t.scenario_id = ps.scenario_id;

    DECLARE @PsScopeBaseline TABLE (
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

    INSERT INTO @PsScopeBaseline
    SELECT ps.scenario_id, ps.case_id, ps.draft_id, ps.scenario_name, ps.scenario_kind,
           ps.input_fingerprint, ps.created_by, ps.created_at, ps.deleted_at,
           ps.captured_draft_revision, ps.snapshot_contract_version
    FROM pt.pricing_scenario AS ps WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @CaseScope AS cs ON cs.case_id = ps.case_id
    WHERE ps.deleted_at IS NULL;

    IF (SELECT COUNT(*) FROM @PsScopeBaseline) <> @ExpectedScenarioScopeCount
        THROW 59636, N'TXN GUARD FAILED: scenario scope header baseline count.', 1;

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
    INNER JOIN @PsScopeBaseline AS b ON b.scenario_id = sr.scenario_id;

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
    INNER JOIN @PsScopeBaseline AS b ON b.scenario_id = res.scenario_id;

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
    INNER JOIN @PsScopeBaseline AS b ON b.scenario_id = sac.scenario_id;

    DECLARE @ResourceCountBaseline TABLE (scenario_id uniqueidentifier NOT NULL PRIMARY KEY, resource_count bigint NOT NULL);
    INSERT INTO @ResourceCountBaseline
    SELECT b.scenario_id, COUNT_BIG(res.scenario_resource_id)
    FROM @PsScopeBaseline AS b
    LEFT JOIN pt.scenario_resource AS res WITH (UPDLOCK, HOLDLOCK) ON res.scenario_id = b.scenario_id
    GROUP BY b.scenario_id;

    DECLARE @CostCountBaseline TABLE (scenario_id uniqueidentifier NOT NULL PRIMARY KEY, cost_count bigint NOT NULL);
    INSERT INTO @CostCountBaseline
    SELECT b.scenario_id, COUNT_BIG(sac.scenario_cost_id)
    FROM @PsScopeBaseline AS b
    LEFT JOIN pt.scenario_additional_cost AS sac WITH (UPDLOCK, HOLDLOCK) ON sac.scenario_id = b.scenario_id
    GROUP BY b.scenario_id;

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
    INNER JOIN @CaseScope AS cs ON cs.case_id = pv.case_id;

    DECLARE @VfrScopeBaseline TABLE (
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

    INSERT INTO @VfrScopeBaseline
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

    DECLARE @RepairAudit TABLE (
        scenario_id uniqueidentifier NOT NULL PRIMARY KEY,
        case_id uniqueidentifier NOT NULL,
        proposal_number nvarchar(64) NOT NULL,
        audit_event_id uniqueidentifier NOT NULL
    );

    INSERT INTO @RepairAudit (scenario_id, case_id, proposal_number, audit_event_id)
    SELECT t.scenario_id, t.case_id, t.proposal_number, NEWID()
    FROM @Targets AS t;

    INSERT INTO pt.case_event (event_id, case_id, actor_user_id, event_type, details_json, occurred_at)
    SELECT r.audit_event_id, r.case_id, @RepairOperatorUserId, N'OperatorDataRepair',
        (
            SELECT r.proposal_number AS proposal_number,
                   CAST(r.scenario_id AS nvarchar(36)) AS scenario_id,
                   @PriorScenarioKind AS previous_scenario_kind,
                   @NewScenarioKind AS new_scenario_kind,
                   @RepairReason AS repair_reason,
                   CAST(@RepairOperatorUserId AS nvarchar(36)) AS repair_operator_user_id,
                   @OperatorNote AS script_name
            FOR JSON PATH, WITHOUT_ARRAY_WRAPPER
        ),
        SYSUTCDATETIME()
    FROM @RepairAudit AS r;

    IF @@ROWCOUNT <> @ExpectedTargetCount
        THROW 59638, N'Audit insert row count mismatch.', 1;

    IF (
        SELECT COUNT(*)
        FROM pt.case_event AS ce
        INNER JOIN @RepairAudit AS r ON r.audit_event_id = ce.event_id
        WHERE ce.event_type = N'OperatorDataRepair' AND ce.actor_user_id = @RepairOperatorUserId
    ) <> @ExpectedTargetCount
        THROW 59638, N'Audit verification by event_id failed before update.', 1;

    UPDATE ps SET ps.scenario_kind = @NewScenarioKind
    FROM pt.pricing_scenario AS ps
    INNER JOIN @Targets AS t ON t.scenario_id = ps.scenario_id
    WHERE ps.scenario_kind = @PriorScenarioKind AND ps.deleted_at IS NULL;

    IF @@ROWCOUNT <> @ExpectedTargetCount
        THROW 59639, N'UPDATE row count mismatch.', 1;

    /* --- Post-update verification --- */
    IF (
        SELECT COUNT(*)
        FROM pt.pricing_scenario AS ps
        INNER JOIN @PinnedTargets AS pt ON pt.scenario_id = ps.scenario_id
        WHERE ps.scenario_kind = @NewScenarioKind AND ps.deleted_at IS NULL
    ) <> @ExpectedTargetCount
        THROW 59640, N'Post-update failed: pinned targets must be LegacyBase.', 1;

    IF (
        SELECT COUNT(*)
        FROM pt.pricing_scenario AS ps
        INNER JOIN @CaseScope AS cs ON cs.case_id = ps.case_id
        WHERE ps.scenario_kind = @NewScenarioKind AND ps.deleted_at IS NULL
    ) <> @ExpectedTargetCount
        THROW 59640, N'Post-update failed: LegacyBase count in scope.', 1;

    IF EXISTS (
        SELECT b.scenario_id, b.case_id, b.draft_id, b.scenario_name, b.input_fingerprint, b.created_by, b.created_at,
               b.deleted_at, b.captured_draft_revision, b.snapshot_contract_version
        FROM @PsBaseline AS b
        INNER JOIN pt.pricing_scenario AS ps ON ps.scenario_id = b.scenario_id
        WHERE ps.case_id <> b.case_id OR ps.draft_id <> b.draft_id OR ps.scenario_name <> b.scenario_name
           OR ps.input_fingerprint <> b.input_fingerprint OR ps.created_by <> b.created_by OR ps.created_at <> b.created_at
           OR (ps.deleted_at IS NULL AND b.deleted_at IS NOT NULL)
           OR (ps.deleted_at IS NOT NULL AND b.deleted_at IS NULL)
           OR (ps.deleted_at IS NOT NULL AND b.deleted_at IS NOT NULL AND ps.deleted_at <> b.deleted_at)
           OR (ps.captured_draft_revision IS NULL AND b.captured_draft_revision IS NOT NULL)
           OR (ps.captured_draft_revision IS NOT NULL AND b.captured_draft_revision IS NULL)
           OR (ps.captured_draft_revision IS NOT NULL AND b.captured_draft_revision IS NOT NULL AND ps.captured_draft_revision <> b.captured_draft_revision)
           OR (ps.snapshot_contract_version IS NULL AND b.snapshot_contract_version IS NOT NULL)
           OR (ps.snapshot_contract_version IS NOT NULL AND b.snapshot_contract_version IS NULL)
           OR (ps.snapshot_contract_version IS NOT NULL AND b.snapshot_contract_version IS NOT NULL AND ps.snapshot_contract_version <> b.snapshot_contract_version)
           OR ps.scenario_kind <> @NewScenarioKind
    )
        THROW 59641, N'Post-update failed: target pricing_scenario columns changed besides scenario_kind.', 1;

    IF (
        SELECT COUNT(*)
        FROM pt.pricing_scenario AS ps
        INNER JOIN @CaseScope AS cs ON cs.case_id = ps.case_id
        WHERE ps.deleted_at IS NULL
    ) <> @ExpectedScenarioScopeCount
        THROW 59651, N'Post-update failed: scenario header count in scope changed.', 1;

    IF EXISTS (
        SELECT b.scenario_id, b.case_id, b.draft_id, b.scenario_name, b.scenario_kind, b.input_fingerprint,
               b.created_by, b.created_at, b.deleted_at, b.captured_draft_revision, b.snapshot_contract_version
        FROM @PsScopeBaseline AS b
        WHERE b.scenario_id NOT IN (SELECT scenario_id FROM @Targets)
        EXCEPT
        SELECT ps.scenario_id, ps.case_id, ps.draft_id, ps.scenario_name, ps.scenario_kind, ps.input_fingerprint,
               ps.created_by, ps.created_at, ps.deleted_at, ps.captured_draft_revision, ps.snapshot_contract_version
        FROM pt.pricing_scenario AS ps
        INNER JOIN @CaseScope AS cs ON cs.case_id = ps.case_id
        WHERE ps.deleted_at IS NULL
          AND ps.scenario_id NOT IN (SELECT scenario_id FROM @Targets)
    )
    OR EXISTS (
        SELECT ps.scenario_id, ps.case_id, ps.draft_id, ps.scenario_name, ps.scenario_kind, ps.input_fingerprint,
               ps.created_by, ps.created_at, ps.deleted_at, ps.captured_draft_revision, ps.snapshot_contract_version
        FROM pt.pricing_scenario AS ps
        INNER JOIN @CaseScope AS cs ON cs.case_id = ps.case_id
        WHERE ps.deleted_at IS NULL
          AND ps.scenario_id NOT IN (SELECT scenario_id FROM @Targets)
        EXCEPT
        SELECT b.scenario_id, b.case_id, b.draft_id, b.scenario_name, b.scenario_kind, b.input_fingerprint,
               b.created_by, b.created_at, b.deleted_at, b.captured_draft_revision, b.snapshot_contract_version
        FROM @PsScopeBaseline AS b
        WHERE b.scenario_id NOT IN (SELECT scenario_id FROM @Targets)
    )
        THROW 59651, N'Post-update failed: non-target scenario headers in scope changed.', 1;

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
        INNER JOIN @PsScopeBaseline AS b ON b.scenario_id = sr.scenario_id
    )
    OR EXISTS (
        SELECT sr.scenario_id, sr.hours_per_month, sr.bench_loading_pct, sr.discount_pct, sr.currency_code,
               sr.calculation_revision, sr.total_cost, sr.total_revenue, sr.cm_pct, sr.projected_gm_pct,
               sr.calculated_at, sr.is_renewal_snapshot, sr.cola_fraction_snapshot, sr.project_vertical_snapshot,
               sr.onshore_gm_ratio_snapshot, sr.offshore_gm_ratio_snapshot, sr.overall_gm_ratio_snapshot
        FROM pt.scenario_result AS sr
        INNER JOIN @PsScopeBaseline AS b ON b.scenario_id = sr.scenario_id
        EXCEPT
        SELECT scenario_id, hours_per_month, bench_loading_pct, discount_pct, currency_code, calculation_revision,
               total_cost, total_revenue, cm_pct, projected_gm_pct, calculated_at,
               is_renewal_snapshot, cola_fraction_snapshot, project_vertical_snapshot,
               onshore_gm_ratio_snapshot, offshore_gm_ratio_snapshot, overall_gm_ratio_snapshot
        FROM @SrBaseline
    )
        THROW 59642, N'Post-update failed: scenario_result row changed in scope.', 1;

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
        INNER JOIN @PsScopeBaseline AS b ON b.scenario_id = res.scenario_id
    )
    OR EXISTS (
        SELECT res.scenario_resource_id, res.scenario_id, res.source_draft_resource_id, res.delivery_side,
               res.category_snapshot, res.role_ref, res.people, res.months, res.billability_pct,
               res.unused_capacity_covered, res.original_cost_rate, res.original_price_rate, res.rate_source_ref,
               res.experience_snapshot, res.location_type, res.notes, res.rate_currency, res.cost_rate, res.price_rate
        FROM pt.scenario_resource AS res
        INNER JOIN @PsScopeBaseline AS b ON b.scenario_id = res.scenario_id
        EXCEPT
        SELECT scenario_resource_id, scenario_id, source_draft_resource_id, delivery_side, category_snapshot, role_ref,
               people, months, billability_pct, unused_capacity_covered, original_cost_rate, original_price_rate,
               rate_source_ref, experience_snapshot, location_type, notes, rate_currency, cost_rate, price_rate
        FROM @ResBaseline
    )
        THROW 59643, N'Post-update failed: scenario_resource snapshot changed in scope.', 1;

    IF EXISTS (
        SELECT scenario_cost_id, scenario_id, cost_type_id, quantity, unit_cost, months FROM @SacBaseline
        EXCEPT
        SELECT sac.scenario_cost_id, sac.scenario_id, sac.cost_type_id, sac.quantity, sac.unit_cost, sac.months
        FROM pt.scenario_additional_cost AS sac
        INNER JOIN @PsScopeBaseline AS b ON b.scenario_id = sac.scenario_id
    )
    OR EXISTS (
        SELECT sac.scenario_cost_id, sac.scenario_id, sac.cost_type_id, sac.quantity, sac.unit_cost, sac.months
        FROM pt.scenario_additional_cost AS sac
        INNER JOIN @PsScopeBaseline AS b ON b.scenario_id = sac.scenario_id
        EXCEPT
        SELECT scenario_cost_id, scenario_id, cost_type_id, quantity, unit_cost, months FROM @SacBaseline
    )
        THROW 59644, N'Post-update failed: scenario_additional_cost snapshot changed in scope.', 1;

    IF EXISTS (
        SELECT b.scenario_id, COUNT_BIG(res.scenario_resource_id) AS resource_count
        FROM @PsScopeBaseline AS b
        LEFT JOIN pt.scenario_resource AS res ON res.scenario_id = b.scenario_id
        GROUP BY b.scenario_id
        EXCEPT
        SELECT scenario_id, resource_count FROM @ResourceCountBaseline
    )
        THROW 59652, N'Post-update failed: scenario_resource_id counts changed in scope.', 1;

    IF EXISTS (
        SELECT b.scenario_id, COUNT_BIG(sac.scenario_cost_id) AS cost_count
        FROM @PsScopeBaseline AS b
        LEFT JOIN pt.scenario_additional_cost AS sac ON sac.scenario_id = b.scenario_id
        GROUP BY b.scenario_id
        EXCEPT
        SELECT scenario_id, cost_count FROM @CostCountBaseline
    )
        THROW 59653, N'Post-update failed: scenario_cost_id counts changed in scope.', 1;

    IF EXISTS (
        SELECT version_id, case_id, version_number, version_status, captured_at, captured_by, source_draft_id,
               captured_draft_revision, submitted_at, submitted_by, governance_version_id
        FROM @PvBaseline
        EXCEPT
        SELECT pv.version_id, pv.case_id, pv.version_number, pv.version_status, pv.captured_at, pv.captured_by,
               pv.source_draft_id, pv.captured_draft_revision, pv.submitted_at, pv.submitted_by, pv.governance_version_id
        FROM pt.pricing_version AS pv
        INNER JOIN @CaseScope AS cs ON cs.case_id = pv.case_id
    )
    OR EXISTS (
        SELECT pv.version_id, pv.case_id, pv.version_number, pv.version_status, pv.captured_at, pv.captured_by,
               pv.source_draft_id, pv.captured_draft_revision, pv.submitted_at, pv.submitted_by, pv.governance_version_id
        FROM pt.pricing_version AS pv
        INNER JOIN @CaseScope AS cs ON cs.case_id = pv.case_id
        EXCEPT
        SELECT version_id, case_id, version_number, version_status, captured_at, captured_by, source_draft_id,
               captured_draft_revision, submitted_at, submitted_by, governance_version_id
        FROM @PvBaseline
    )
        THROW 59655, N'Post-update failed: pricing_version rows in proposal scope changed.', 1;

    IF EXISTS (
        SELECT version_id, onshore_cost, offshore_cost, bench_cost, additional_cost, ip_product_cost, ip_product_revenue,
               total_cost, total_revenue, cm_pct, projected_onshore_gm_pct, projected_offshore_gm_pct,
               total_projected_gm_pct, calculator_revision, calculated_at
        FROM @VfrScopeBaseline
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
        FROM @VfrScopeBaseline
    )
        THROW 59647, N'Post-update failed: version_financial_result rows in proposal scope changed.', 1;

    IF (
        SELECT COUNT(*)
        FROM pt.case_event AS ce
        INNER JOIN @RepairAudit AS r ON r.audit_event_id = ce.event_id
        WHERE ce.event_type = N'OperatorDataRepair' AND ce.actor_user_id = @RepairOperatorUserId
    ) <> @ExpectedTargetCount
        THROW 59654, N'Post-update failed: OperatorDataRepair audit event verification.', 1;

    SELECT N'pre_commit_verification' AS section,
           @Execute AS execute_flag,
           @ExpectedScenarioScopeCount AS scenario_headers_in_scope,
           (SELECT COUNT(*) FROM pt.pricing_scenario AS ps
            INNER JOIN @PinnedTargets AS pt ON pt.scenario_id = ps.scenario_id
            WHERE ps.scenario_kind = @NewScenarioKind) AS pinned_legacy_base_targets,
           (SELECT STRING_AGG(CAST(audit_event_id AS nvarchar(36)), N', ') FROM @RepairAudit) AS audit_event_ids;

    IF @Execute = 1
    BEGIN
        COMMIT TRANSACTION;
        PRINT N'Legacy Base reclassify committed.';
    END
    ELSE
    BEGIN
        ROLLBACK TRANSACTION;
        PRINT N'Dry-run OK — set @Execute = 1 to commit.';
    END
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
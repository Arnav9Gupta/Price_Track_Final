/*
  local_dev_legacy_scenario_reclassify_apply.sql
  CONTROLLED APPLY — reclassify exactly three authorized legacy Base rows to LegacyBase.

  Configure:
    @RepairOperatorUserId — active admin with pricing:admin:write (when seeded)
    @ConfirmApply = 1 after preview
    @Execute = 1 to COMMIT (default 0 = dry-run rollback inside TRY)

  Only scenario_kind changes on the three resolved targets. No constraint drops.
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

DECLARE @Confirmed0001 uniqueidentifier = N'37D97962-98B4-55B2-BB59-A4B95CD48C01';
DECLARE @ExpectedTargetCount int = 3;
DECLARE @ExpectedLegacySavedCount int = 5;
DECLARE @NewScenarioKind nvarchar(32) = N'LegacyBase';
DECLARE @PriorScenarioKind nvarchar(32) = N'Base';

/* --- Schema preflight (same contract as preview) --- */
DECLARE @ReqObjects TABLE (obj sysname NOT NULL PRIMARY KEY);
INSERT INTO @ReqObjects (obj) VALUES
    (N'pt.pricing_case'), (N'pt.pricing_scenario'), (N'pt.scenario_result'),
    (N'pt.scenario_resource'), (N'pt.scenario_additional_cost'),
    (N'pt.pricing_version'), (N'pt.version_financial_result'), (N'pt.case_event'),
    (N'dbo.auth_users'), (N'dbo.user_roles'), (N'dbo.access_role'),
    (N'dbo.access_permission'), (N'dbo.access_role_permission');

IF EXISTS (SELECT 1 FROM @ReqObjects AS o WHERE OBJECT_ID(o.obj, N'U') IS NULL)
    THROW 59623, N'Schema preflight failed — mandatory table missing.', 1;

DECLARE @KindCheck nvarchar(max) = (
    SELECT TOP (1) cc.definition
    FROM sys.check_constraints AS cc
    WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_scenario')
      AND (cc.name LIKE N'%kind%' OR cc.definition LIKE N'%scenario_kind%')
    ORDER BY cc.name
);

IF @KindCheck IS NOT NULL
   AND @KindCheck NOT LIKE N'%LegacyBase%'
   AND @KindCheck LIKE N'%scenario_kind%'
   AND @KindCheck LIKE N'%Saved%'
BEGIN
    THROW 59624,
        N'scenario_kind CHECK does not permit LegacyBase — author a separate migration to extend the CHECK before apply.',
        1;
END

IF @ConfirmApply <> 1
    THROW 59625, N'Set @ConfirmApply = 1 after successful preview.', 1;

IF @RepairOperatorUserId IS NULL
    THROW 59626, N'Set @RepairOperatorUserId to an active authorized repair operator dbo.auth_users.id.', 1;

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

DECLARE @AuthorizedCatalog TABLE (
    proposal_number nvarchar(64) NOT NULL PRIMARY KEY,
    scenario_name nvarchar(160) NOT NULL,
    confirmed_scenario_id uniqueidentifier NULL
);

INSERT INTO @AuthorizedCatalog (proposal_number, scenario_name, confirmed_scenario_id) VALUES
    (N'PT5A-2026-0001', N'Base example 1', @Confirmed0001),
    (N'PT5A-2026-0002', N'Base example 2', NULL),
    (N'PT5A-2026-0003', N'Base example 3', NULL);

DECLARE @Targets TABLE (
    proposal_number nvarchar(64) NOT NULL,
    scenario_id uniqueidentifier NOT NULL PRIMARY KEY,
    case_id uniqueidentifier NOT NULL,
    scenario_name nvarchar(160) NOT NULL,
    draft_id uniqueidentifier NOT NULL,
    input_fingerprint nvarchar(128) NOT NULL,
    created_by uniqueidentifier NOT NULL,
    created_at datetime2(3) NOT NULL,
    captured_draft_revision nvarchar(128) NULL,
    snapshot_contract_version int NULL
);

INSERT INTO @Targets (
    proposal_number, scenario_id, case_id, scenario_name, draft_id,
    input_fingerprint, created_by, created_at, captured_draft_revision, snapshot_contract_version
)
SELECT
    ac.proposal_number,
    ps.scenario_id,
    ps.case_id,
    ps.scenario_name,
    ps.draft_id,
    ps.input_fingerprint,
    ps.created_by,
    ps.created_at,
    ps.captured_draft_revision,
    ps.snapshot_contract_version
FROM @AuthorizedCatalog AS ac
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = ac.proposal_number
INNER JOIN pt.pricing_scenario AS ps ON ps.case_id = pc.case_id
    AND ps.scenario_name = ac.scenario_name
    AND ps.scenario_kind = @PriorScenarioKind
    AND ps.deleted_at IS NULL;

IF EXISTS (
    SELECT 1
    FROM @AuthorizedCatalog AS ac
    INNER JOIN @Targets AS t ON t.proposal_number = ac.proposal_number
    WHERE ac.confirmed_scenario_id IS NOT NULL AND t.scenario_id <> ac.confirmed_scenario_id
)
    THROW 59630, N'GUARD FAILED: PT5A-2026-0001 scenario_id mismatch.', 1;

IF (SELECT COUNT(*) FROM @Targets) <> @ExpectedTargetCount
    THROW 59631, N'GUARD FAILED: Expected exactly 3 authorized Base targets.', 1;

IF EXISTS (
    SELECT 1 FROM @Targets
    WHERE snapshot_contract_version IS NOT NULL
      AND captured_draft_revision IS NOT NULL
      AND LEN(captured_draft_revision) = 64
)
    THROW 59632, N'GUARD FAILED: Target already full-v1 complete.', 1;

IF (
    SELECT COUNT(*)
    FROM pt.pricing_scenario AS ps
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = ps.case_id
    WHERE pc.proposal_number IN (
        N'PT5A-2026-0001', N'PT5A-2026-0002', N'PT5A-2026-0003', N'PT5A-2026-0011'
    )
      AND ps.scenario_kind = N'Saved'
      AND ps.deleted_at IS NULL
) <> @ExpectedLegacySavedCount
    THROW 59633, N'GUARD FAILED: Expected exactly 5 legacy Saved scenarios unchanged.', 1;

DECLARE @Case0001 uniqueidentifier = (
    SELECT TOP (1) case_id FROM @Targets WHERE proposal_number = N'PT5A-2026-0001'
);

BEGIN TRY
    BEGIN TRANSACTION;

    IF (SELECT COUNT(*) FROM @Targets AS t
        INNER JOIN pt.pricing_scenario AS ps WITH (UPDLOCK, HOLDLOCK) ON ps.scenario_id = t.scenario_id
        WHERE ps.scenario_kind = @PriorScenarioKind AND ps.deleted_at IS NULL) <> @ExpectedTargetCount
        THROW 59634, N'TXN GUARD FAILED: target Base row count under lock.', 1;

    IF NOT EXISTS (SELECT 1 FROM dbo.auth_users WHERE id = @RepairOperatorUserId AND status = N'active')
        THROW 59635, N'TXN GUARD FAILED: repair operator inactive.', 1;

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
    SELECT
        ps.scenario_id, ps.case_id, ps.draft_id, ps.scenario_name, ps.scenario_kind,
        ps.input_fingerprint, ps.created_by, ps.created_at, ps.deleted_at,
        ps.captured_draft_revision, ps.snapshot_contract_version
    FROM pt.pricing_scenario AS ps WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @Targets AS t ON t.scenario_id = ps.scenario_id;

    IF (SELECT COUNT(*) FROM @PsBaseline WHERE scenario_kind = @PriorScenarioKind) <> @ExpectedTargetCount
        THROW 59636, N'TXN GUARD FAILED: baseline scenario_kind not all Base.', 1;

    DECLARE @SrBaseline TABLE (
        scenario_id uniqueidentifier NOT NULL PRIMARY KEY,
        total_cost decimal(19, 4) NULL,
        total_revenue decimal(19, 4) NULL,
        cm_pct decimal(11, 6) NULL,
        hours_per_month decimal(18, 4) NULL,
        bench_loading_pct decimal(11, 6) NULL,
        calculation_revision nvarchar(64) NULL
    );

    INSERT INTO @SrBaseline
    SELECT
        sr.scenario_id,
        sr.total_cost,
        sr.total_revenue,
        sr.cm_pct,
        sr.hours_per_month,
        sr.bench_loading_pct,
        sr.calculation_revision
    FROM pt.scenario_result AS sr WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @Targets AS t ON t.scenario_id = sr.scenario_id;

    DECLARE @ResourceCountBaseline TABLE (
        scenario_id uniqueidentifier NOT NULL PRIMARY KEY,
        resource_count int NOT NULL
    );

    INSERT INTO @ResourceCountBaseline (scenario_id, resource_count)
    SELECT t.scenario_id, COUNT_BIG(*)
    FROM @Targets AS t
    LEFT JOIN pt.scenario_resource AS res WITH (UPDLOCK, HOLDLOCK) ON res.scenario_id = t.scenario_id
    GROUP BY t.scenario_id;

    DECLARE @CostCountBaseline TABLE (
        scenario_id uniqueidentifier NOT NULL PRIMARY KEY,
        cost_count int NOT NULL
    );

    INSERT INTO @CostCountBaseline (scenario_id, cost_count)
    SELECT t.scenario_id, COUNT_BIG(*)
    FROM @Targets AS t
    LEFT JOIN pt.scenario_additional_cost AS sac WITH (UPDLOCK, HOLDLOCK) ON sac.scenario_id = t.scenario_id
    GROUP BY t.scenario_id;

    DECLARE @VfrBaseline TABLE (
        version_number int NOT NULL PRIMARY KEY,
        total_revenue decimal(19, 4) NULL,
        total_cost decimal(19, 4) NULL,
        cm_pct decimal(11, 6) NULL,
        total_projected_gm_pct decimal(11, 6) NULL
    );

    INSERT INTO @VfrBaseline (version_number, total_revenue, total_cost, cm_pct, total_projected_gm_pct)
    SELECT pv.version_number, vfr.total_revenue, vfr.total_cost, vfr.cm_pct, vfr.total_projected_gm_pct
    FROM pt.pricing_version AS pv WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN pt.version_financial_result AS vfr WITH (UPDLOCK, HOLDLOCK) ON vfr.version_id = pv.version_id
    WHERE pv.case_id = @Case0001 AND pv.version_number IN (2, 3);

    IF (SELECT COUNT(*) FROM @VfrBaseline) <> 2
        THROW 59637, N'TXN GUARD FAILED: PT5A-0001 V2/V3 financial baseline rows.', 1;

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
    SELECT
        r.audit_event_id,
        r.case_id,
        @RepairOperatorUserId,
        N'OperatorDataRepair',
        (
            SELECT
                r.proposal_number AS proposal_number,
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

    UPDATE ps
    SET ps.scenario_kind = @NewScenarioKind
    FROM pt.pricing_scenario AS ps
    INNER JOIN @Targets AS t ON t.scenario_id = ps.scenario_id
    WHERE ps.scenario_kind = @PriorScenarioKind AND ps.deleted_at IS NULL;

    IF @@ROWCOUNT <> @ExpectedTargetCount
        THROW 59639, N'UPDATE row count mismatch.', 1;

    IF EXISTS (
        SELECT 1
        FROM @Targets AS t
        INNER JOIN pt.pricing_scenario AS ps ON ps.scenario_id = t.scenario_id
        WHERE ps.scenario_kind <> @NewScenarioKind
    )
        THROW 59640, N'Post-update verification failed: target scenario_kind.', 1;

    IF EXISTS (
        SELECT 1
        FROM @PsBaseline AS b
        INNER JOIN pt.pricing_scenario AS ps ON ps.scenario_id = b.scenario_id
        WHERE ps.case_id <> b.case_id
           OR ps.draft_id <> b.draft_id
           OR ps.scenario_name <> b.scenario_name
           OR ps.input_fingerprint <> b.input_fingerprint
           OR ps.created_by <> b.created_by
           OR ps.created_at <> b.created_at
           OR (ps.deleted_at IS NULL AND b.deleted_at IS NOT NULL)
           OR (ps.deleted_at IS NOT NULL AND b.deleted_at IS NULL)
           OR (ps.deleted_at IS NOT NULL AND b.deleted_at IS NOT NULL AND ps.deleted_at <> b.deleted_at)
           OR (ps.captured_draft_revision IS NULL AND b.captured_draft_revision IS NOT NULL)
           OR (ps.captured_draft_revision IS NOT NULL AND b.captured_draft_revision IS NULL)
           OR (ps.captured_draft_revision IS NOT NULL AND b.captured_draft_revision IS NOT NULL
               AND ps.captured_draft_revision <> b.captured_draft_revision)
           OR (ps.snapshot_contract_version IS NULL AND b.snapshot_contract_version IS NOT NULL)
           OR (ps.snapshot_contract_version IS NOT NULL AND b.snapshot_contract_version IS NULL)
           OR (ps.snapshot_contract_version IS NOT NULL AND b.snapshot_contract_version IS NOT NULL
               AND ps.snapshot_contract_version <> b.snapshot_contract_version)
    )
        THROW 59641, N'Post-update verification failed: non-kind pricing_scenario columns changed.', 1;

    IF EXISTS (
        SELECT 1
        FROM @SrBaseline AS b
        INNER JOIN pt.scenario_result AS sr ON sr.scenario_id = b.scenario_id
        WHERE (sr.total_cost IS NULL AND b.total_cost IS NOT NULL)
           OR (sr.total_cost IS NOT NULL AND b.total_cost IS NULL)
           OR (sr.total_cost IS NOT NULL AND b.total_cost IS NOT NULL AND sr.total_cost <> b.total_cost)
           OR (sr.total_revenue IS NULL AND b.total_revenue IS NOT NULL)
           OR (sr.total_revenue IS NOT NULL AND b.total_revenue IS NULL)
           OR (sr.total_revenue IS NOT NULL AND b.total_revenue IS NOT NULL AND sr.total_revenue <> b.total_revenue)
           OR (sr.cm_pct IS NULL AND b.cm_pct IS NOT NULL)
           OR (sr.cm_pct IS NOT NULL AND b.cm_pct IS NULL)
           OR (sr.cm_pct IS NOT NULL AND b.cm_pct IS NOT NULL AND sr.cm_pct <> b.cm_pct)
           OR (sr.hours_per_month IS NULL AND b.hours_per_month IS NOT NULL)
           OR (sr.hours_per_month IS NOT NULL AND b.hours_per_month IS NULL)
           OR (sr.hours_per_month IS NOT NULL AND b.hours_per_month IS NOT NULL AND sr.hours_per_month <> b.hours_per_month)
           OR (sr.bench_loading_pct IS NULL AND b.bench_loading_pct IS NOT NULL)
           OR (sr.bench_loading_pct IS NOT NULL AND b.bench_loading_pct IS NULL)
           OR (sr.bench_loading_pct IS NOT NULL AND b.bench_loading_pct IS NOT NULL AND sr.bench_loading_pct <> b.bench_loading_pct)
           OR (sr.calculation_revision IS NULL AND b.calculation_revision IS NOT NULL)
           OR (sr.calculation_revision IS NOT NULL AND b.calculation_revision IS NULL)
           OR (sr.calculation_revision IS NOT NULL AND b.calculation_revision IS NOT NULL
               AND sr.calculation_revision <> b.calculation_revision)
    )
        THROW 59642, N'Post-update verification failed: scenario_result financial snapshot changed.', 1;

    IF EXISTS (
        SELECT 1
        FROM @ResourceCountBaseline AS b
        INNER JOIN (
            SELECT res.scenario_id, COUNT_BIG(*) AS resource_count
            FROM pt.scenario_resource AS res
            INNER JOIN @Targets AS t ON t.scenario_id = res.scenario_id
            GROUP BY res.scenario_id
        ) AS cur ON cur.scenario_id = b.scenario_id
        WHERE cur.resource_count <> b.resource_count
    )
    OR EXISTS (
        SELECT 1 FROM @ResourceCountBaseline AS b
        WHERE b.resource_count > 0
          AND NOT EXISTS (SELECT 1 FROM pt.scenario_resource AS res WHERE res.scenario_id = b.scenario_id)
    )
        THROW 59643, N'Post-update verification failed: scenario_resource row counts changed.', 1;

    IF EXISTS (
        SELECT 1
        FROM @CostCountBaseline AS b
        LEFT JOIN (
            SELECT sac.scenario_id, COUNT_BIG(*) AS cost_count
            FROM pt.scenario_additional_cost AS sac
            INNER JOIN @Targets AS t ON t.scenario_id = sac.scenario_id
            GROUP BY sac.scenario_id
        ) AS cur ON cur.scenario_id = b.scenario_id
        WHERE ISNULL(cur.cost_count, 0) <> b.cost_count
    )
        THROW 59644, N'Post-update verification failed: scenario_additional_cost row counts changed.', 1;

    IF (
        SELECT COUNT(*)
        FROM pt.pricing_scenario AS ps
        INNER JOIN pt.pricing_case AS pc ON pc.case_id = ps.case_id
        WHERE pc.proposal_number IN (N'PT5A-2026-0001', N'PT5A-2026-0002', N'PT5A-2026-0003')
          AND ps.scenario_kind = @PriorScenarioKind
          AND ps.deleted_at IS NULL
    ) <> 0
        THROW 59645, N'Post-update verification failed: Base rows remain on authorized proposals.', 1;

    IF (
        SELECT COUNT(*)
        FROM pt.pricing_scenario AS ps
        INNER JOIN pt.pricing_case AS pc ON pc.case_id = ps.case_id
        WHERE pc.proposal_number IN (
            N'PT5A-2026-0001', N'PT5A-2026-0002', N'PT5A-2026-0003', N'PT5A-2026-0011'
        )
          AND ps.scenario_kind = N'Saved'
          AND ps.deleted_at IS NULL
    ) <> @ExpectedLegacySavedCount
        THROW 59646, N'Post-update verification failed: legacy Saved scenario count.', 1;

    IF EXISTS (
        SELECT 1
        FROM @VfrBaseline AS b
        INNER JOIN pt.pricing_version AS pv ON pv.case_id = @Case0001 AND pv.version_number = b.version_number
        INNER JOIN pt.version_financial_result AS vfr ON vfr.version_id = pv.version_id
        WHERE (vfr.total_revenue IS NULL AND b.total_revenue IS NOT NULL)
           OR (vfr.total_revenue IS NOT NULL AND b.total_revenue IS NULL)
           OR (vfr.total_revenue IS NOT NULL AND b.total_revenue IS NOT NULL AND vfr.total_revenue <> b.total_revenue)
           OR (vfr.total_cost IS NULL AND b.total_cost IS NOT NULL)
           OR (vfr.total_cost IS NOT NULL AND b.total_cost IS NULL)
           OR (vfr.total_cost IS NOT NULL AND b.total_cost IS NOT NULL AND vfr.total_cost <> b.total_cost)
           OR (vfr.cm_pct IS NULL AND b.cm_pct IS NOT NULL)
           OR (vfr.cm_pct IS NOT NULL AND b.cm_pct IS NULL)
           OR (vfr.cm_pct IS NOT NULL AND b.cm_pct IS NOT NULL AND vfr.cm_pct <> b.cm_pct)
           OR (vfr.total_projected_gm_pct IS NULL AND b.total_projected_gm_pct IS NOT NULL)
           OR (vfr.total_projected_gm_pct IS NOT NULL AND b.total_projected_gm_pct IS NULL)
           OR (vfr.total_projected_gm_pct IS NOT NULL AND b.total_projected_gm_pct IS NOT NULL
               AND vfr.total_projected_gm_pct <> b.total_projected_gm_pct)
    )
        THROW 59647, N'Post-update verification failed: PT5A-0001 V2/V3 official financials changed.', 1;

    IF (
        SELECT COUNT(*)
        FROM pt.pricing_scenario AS ps
        WHERE ps.scenario_kind = @NewScenarioKind AND ps.deleted_at IS NULL
          AND ps.scenario_id IN (SELECT scenario_id FROM @Targets)
    ) <> @ExpectedTargetCount
        THROW 59648, N'Post-update verification failed: LegacyBase count on targets.', 1;

    SELECT N'pre_commit_verification' AS section,
           @ExpectedTargetCount AS targets_reclassified,
           @Execute AS execute_flag,
           (SELECT COUNT(*) FROM pt.pricing_scenario WHERE scenario_kind = @NewScenarioKind AND deleted_at IS NULL
              AND scenario_id IN (SELECT scenario_id FROM @Targets)) AS legacy_base_on_targets;

    IF @Execute = 1
    BEGIN
        COMMIT TRANSACTION;
        PRINT N'Legacy Base scenario reclassify committed.';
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
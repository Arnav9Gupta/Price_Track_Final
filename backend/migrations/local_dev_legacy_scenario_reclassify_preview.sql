/*
  local_dev_legacy_scenario_reclassify_preview.sql
  READ-ONLY — preview reclassify exactly three authorized legacy Base scenarios to LegacyBase.

  Authorized scope (proposals + names only — scenario IDs 0002/0003 resolved from DB):
    PT5A-2026-0001 — Base example 1  (confirmed ID below)
    PT5A-2026-0002 — Base example 2
    PT5A-2026-0003 — Base example 3

  Does NOT touch Saved scenarios or other Base rows.
  Cursor does not execute this script.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59600, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @Confirmed0001 uniqueidentifier = N'37D97962-98B4-55B2-BB59-A4B95CD48C01';
DECLARE @ExpectedTargetCount int = 3;
DECLARE @PermAdminWrite nvarchar(96) = N'pricing:admin:write';

/* --- Schema preflight --- */
DECLARE @ReqObjects TABLE (obj sysname NOT NULL PRIMARY KEY);
INSERT INTO @ReqObjects (obj) VALUES
    (N'pt.pricing_case'),
    (N'pt.pricing_scenario'),
    (N'pt.scenario_result'),
    (N'pt.scenario_resource'),
    (N'pt.scenario_additional_cost'),
    (N'pt.pricing_version'),
    (N'pt.version_financial_result'),
    (N'pt.case_event'),
    (N'dbo.auth_users'),
    (N'dbo.user_roles'),
    (N'dbo.access_role'),
    (N'dbo.access_permission'),
    (N'dbo.access_role_permission');

SELECT N'schema_object_missing' AS guard, o.obj
FROM @ReqObjects AS o
WHERE OBJECT_ID(o.obj, N'U') IS NULL;

IF EXISTS (SELECT 1 FROM @ReqObjects AS o WHERE OBJECT_ID(o.obj, N'U') IS NULL)
    THROW 59601, N'Schema preflight failed — mandatory table missing.', 1;

DECLARE @ReqColumns TABLE (table_name sysname NOT NULL, column_name sysname NOT NULL, PRIMARY KEY (table_name, column_name));
INSERT INTO @ReqColumns (table_name, column_name) VALUES
    (N'pt.pricing_scenario', N'scenario_id'),
    (N'pt.pricing_scenario', N'case_id'),
    (N'pt.pricing_scenario', N'draft_id'),
    (N'pt.pricing_scenario', N'scenario_name'),
    (N'pt.pricing_scenario', N'scenario_kind'),
    (N'pt.pricing_scenario', N'input_fingerprint'),
    (N'pt.pricing_scenario', N'created_by'),
    (N'pt.pricing_scenario', N'created_at'),
    (N'pt.pricing_scenario', N'deleted_at'),
    (N'pt.pricing_scenario', N'captured_draft_revision'),
    (N'pt.pricing_scenario', N'snapshot_contract_version'),
    (N'pt.scenario_result', N'scenario_id'),
    (N'pt.scenario_result', N'total_cost'),
    (N'pt.scenario_result', N'total_revenue'),
    (N'pt.scenario_result', N'cm_pct'),
    (N'pt.scenario_result', N'hours_per_month'),
    (N'pt.scenario_result', N'bench_loading_pct'),
    (N'pt.scenario_result', N'calculation_revision'),
    (N'pt.case_event', N'event_id'),
    (N'pt.case_event', N'case_id'),
    (N'pt.case_event', N'actor_user_id'),
    (N'pt.case_event', N'event_type'),
    (N'pt.case_event', N'details_json'),
    (N'pt.case_event', N'occurred_at'),
    (N'dbo.auth_users', N'id'),
    (N'dbo.auth_users', N'status'),
    (N'dbo.user_roles', N'user_id'),
    (N'dbo.user_roles', N'role'),
    (N'dbo.user_roles', N'is_active');

SELECT N'schema_column_missing' AS guard, rc.table_name, rc.column_name
FROM @ReqColumns AS rc
LEFT JOIN sys.columns AS c ON c.object_id = OBJECT_ID(rc.table_name) AND c.name = rc.column_name
WHERE c.column_id IS NULL;

IF EXISTS (
    SELECT 1 FROM @ReqColumns AS rc
    LEFT JOIN sys.columns AS c ON c.object_id = OBJECT_ID(rc.table_name) AND c.name = rc.column_name
    WHERE c.column_id IS NULL
)
    THROW 59602, N'Schema preflight failed — mandatory column missing.', 1;

/* --- scenario_kind CHECK / index compatibility --- */
SELECT N'pricing_scenario_check_constraints' AS section,
       cc.name AS constraint_name,
       cc.definition AS definition
FROM sys.check_constraints AS cc
WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_scenario');

DECLARE @KindCheck nvarchar(max) = (
    SELECT TOP (1) cc.definition
    FROM sys.check_constraints AS cc
    WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_scenario')
      AND cc.name LIKE N'%kind%'
    ORDER BY cc.name
);

IF @KindCheck IS NOT NULL
   AND @KindCheck NOT LIKE N'%LegacyBase%'
   AND (
         @KindCheck LIKE N'%Base%'
         AND @KindCheck LIKE N'%Saved%'
         AND @KindCheck NOT LIKE N'%Legacy%'
       )
BEGIN
    SELECT N'constraint_warning' AS section,
           N'scenario_kind CHECK may reject LegacyBase — review definition above before apply' AS message,
           @KindCheck AS sampled_definition;
END
ELSE
BEGIN
    SELECT N'constraint_note' AS section,
           N'No restrictive scenario_kind CHECK detected, or LegacyBase already permitted' AS message;
END

SELECT N'base_unique_indexes' AS section,
       i.name AS index_name,
       i.is_unique,
       i.has_filter,
       i.filter_definition
FROM sys.indexes AS i
WHERE i.object_id = OBJECT_ID(N'pt.pricing_scenario')
  AND i.name = N'UX_pricing_scenario_one_base_per_case';

SELECT N'index_note' AS section,
       N'Filtered unique index applies only to scenario_kind = Base AND deleted_at IS NULL; LegacyBase rows do not consume the one-Base slot' AS message;

/* --- Authorized target resolution (IDs from DB; 0001 cross-check only) --- */
DECLARE @AuthorizedCatalog TABLE (
    proposal_number nvarchar(64) NOT NULL PRIMARY KEY,
    scenario_name nvarchar(160) NOT NULL,
    confirmed_scenario_id uniqueidentifier NULL
);

INSERT INTO @AuthorizedCatalog (proposal_number, scenario_name, confirmed_scenario_id) VALUES
    (N'PT5A-2026-0001', N'Base example 1', @Confirmed0001),
    (N'PT5A-2026-0002', N'Base example 2', NULL),
    (N'PT5A-2026-0003', N'Base example 3', NULL);

DECLARE @ResolvedTargets TABLE (
    proposal_number nvarchar(64) NOT NULL,
    scenario_id uniqueidentifier NOT NULL PRIMARY KEY,
    case_id uniqueidentifier NOT NULL,
    scenario_name nvarchar(160) NOT NULL,
    snapshot_contract_version int NULL,
    captured_draft_revision nvarchar(128) NULL,
    id_confirmed bit NOT NULL
);

INSERT INTO @ResolvedTargets (
    proposal_number, scenario_id, case_id, scenario_name,
    snapshot_contract_version, captured_draft_revision, id_confirmed
)
SELECT
    ac.proposal_number,
    ps.scenario_id,
    ps.case_id,
    ps.scenario_name,
    ps.snapshot_contract_version,
    ps.captured_draft_revision,
    CASE
        WHEN ac.confirmed_scenario_id IS NOT NULL AND ps.scenario_id = ac.confirmed_scenario_id THEN 1
        WHEN ac.confirmed_scenario_id IS NULL THEN 1
        ELSE 0
    END
FROM @AuthorizedCatalog AS ac
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = ac.proposal_number
INNER JOIN pt.pricing_scenario AS ps ON ps.case_id = pc.case_id
    AND ps.scenario_name = ac.scenario_name
    AND ps.scenario_kind = N'Base'
    AND ps.deleted_at IS NULL;

SELECT N'resolved_targets' AS section, * FROM @ResolvedTargets ORDER BY proposal_number;

IF EXISTS (SELECT 1 FROM @ResolvedTargets WHERE id_confirmed = 0)
    THROW 59603, N'GUARD FAILED: PT5A-2026-0001 scenario_id does not match confirmed 37D97962-98B4-55B2-BB59-A4B95CD48C01.', 1;

IF (SELECT COUNT(*) FROM @ResolvedTargets) <> @ExpectedTargetCount
    THROW 59604, N'GUARD FAILED: Expected exactly 3 authorized legacy Base targets — verify names and proposal_number.', 1;

IF EXISTS (
    SELECT 1
    FROM @ResolvedTargets
    WHERE snapshot_contract_version IS NOT NULL
      AND captured_draft_revision IS NOT NULL
      AND LEN(captured_draft_revision) = 64
)
    THROW 59605, N'GUARD FAILED: A target row already appears full-v1 complete — reclassify not appropriate.', 1;

/* --- Saved scenarios unchanged (five legacy Saved across four proposals) --- */
SELECT N'legacy_saved_scenarios_reference' AS section,
       pc.proposal_number,
       ps.scenario_id,
       ps.scenario_name,
       ps.scenario_kind
FROM pt.pricing_case AS pc
INNER JOIN pt.pricing_scenario AS ps ON ps.case_id = pc.case_id AND ps.deleted_at IS NULL
WHERE pc.proposal_number IN (N'PT5A-2026-0001', N'PT5A-2026-0002', N'PT5A-2026-0003', N'PT5A-2026-0011')
  AND ps.scenario_kind = N'Saved'
ORDER BY pc.proposal_number, ps.scenario_name;

/* --- PT5A-0001 official version financial baseline (immutable reference) --- */
DECLARE @Case0001 uniqueidentifier = (
    SELECT TOP (1) case_id FROM pt.pricing_case WHERE proposal_number = N'PT5A-2026-0001'
);

SELECT N'pt5a_v2_v3_financial_baseline' AS section,
       pv.version_number,
       vfr.total_revenue,
       vfr.total_cost,
       vfr.cm_pct,
       vfr.total_projected_gm_pct
FROM pt.pricing_version AS pv
INNER JOIN pt.version_financial_result AS vfr ON vfr.version_id = pv.version_id
WHERE pv.case_id = @Case0001
  AND pv.version_number IN (2, 3)
ORDER BY pv.version_number;

SELECT N'operator_eligibility_template' AS section,
       N'Set @RepairOperatorUserId on APPLY to active admin with pricing:admin:write when seeded' AS instruction;

DECLARE @RepairOperatorUserId uniqueidentifier = NULL;
IF @RepairOperatorUserId IS NOT NULL
BEGIN
    SELECT N'repair_operator_check' AS section, u.id, u.email, u.status
    FROM dbo.auth_users AS u
    WHERE u.id = @RepairOperatorUserId;
END

SELECT N'preview_summary' AS section,
       @ExpectedTargetCount AS expected_targets,
       (SELECT COUNT(*) FROM @ResolvedTargets) AS resolved_targets,
       N'Only scenario_kind Base → LegacyBase on resolved_targets when APPLY succeeds' AS mutation_scope;
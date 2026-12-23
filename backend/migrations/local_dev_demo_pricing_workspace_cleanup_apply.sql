/*
  local_dev_demo_pricing_workspace_cleanup_apply.sql — PriceTrack_Dev only.

  Verified inventory: 15 proposals / case IDs. Mutation scope: 11 editable working drafts.
  Protected Approved: 0001, 0002, 0011, 0013 — must remain byte-identical on protected baselines.

  @ConfirmApply = 0 — preflight + eligible counts only (no transaction).
  @ConfirmApply = 1, @Execute = 0 — transactional dry-run (mutate + EXCEPT checks, ROLLBACK).
  @ConfirmApply = 1, @Execute = 1 — COMMIT when all guards pass.

  Defaults match SSMS-verified aggregates (do not auto-adapt on mismatch — abort).
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59101, N'Wrong database — run against PriceTrack_Dev only', 1;

IF @@TRANCOUNT > 0 OR XACT_STATE() <> 0
    THROW 59102, N'Current session has an open transaction — resolve before apply', 1;

DECLARE @ConfirmApply bit = 0;
DECLARE @Execute bit = 0;
DECLARE @ExpectedEligibleCaseCount int = 11;
DECLARE @ExpectedDraftResourceDeletes bigint = 25;
DECLARE @ExpectedDraftAdditionalCostDeletes bigint = 17;

IF OBJECT_ID(N'[sandbox_project-track].dbo.salesforce_opportunities', N'U') IS NULL
    THROW 59103, N'sandbox_project-track.dbo.salesforce_opportunities not visible', 1;

IF OBJECT_ID(N'pt.hr_cost_request', N'U') IS NULL
    THROW 59104, N'pt.hr_cost_request not deployed — abort', 1;

DECLARE @DemoInventory TABLE (
    proposal_number nvarchar(64) NOT NULL PRIMARY KEY,
    expected_case_id uniqueidentifier NOT NULL,
    inventory_scope nvarchar(32) NOT NULL,
    expected_case_status nvarchar(32) NOT NULL,
    expected_resource_rows int NOT NULL,
    expected_dac_rows int NOT NULL
);

INSERT INTO @DemoInventory (
    proposal_number, expected_case_id, inventory_scope, expected_case_status, expected_resource_rows, expected_dac_rows
)
VALUES
    (N'PT5A-2026-0001', 'E44070B4-C7CD-51A9-BE17-F01816D3C9DA', N'PROTECTED_APPROVED', N'Approved', 8, 7),
    (N'PT5A-2026-0002', 'D6664878-5E84-55B0-9AE3-A640A887A41D', N'PROTECTED_APPROVED', N'Approved', 4, 7),
    (N'PT5A-2026-0003', '4CC647A8-0FF6-574E-9225-2D9235C1BE11', N'CLEANUP_DRAFT', N'Draft', 4, 1),
    (N'PT5A-2026-0004', '25C6BD58-ED05-5F5C-8531-38B113C522F7', N'CLEANUP_DRAFT', N'Draft', 2, 1),
    (N'PT5A-2026-0005', '76D962F2-A15F-5CE4-B508-2C051ECF49ED', N'CLEANUP_DRAFT', N'Draft', 2, 1),
    (N'PT5A-2026-0006', '582C7D3A-75C1-5741-AA25-30C6653C2BA7', N'CLEANUP_DRAFT', N'Draft', 2, 1),
    (N'PT5A-2026-0007', 'DB782C22-9DFD-5746-9A6B-EF1ED00EF714', N'CLEANUP_DRAFT', N'Draft', 3, 1),
    (N'PT5A-2026-0008', 'F78672C8-814E-5492-8E3C-9DD06EE3E4E8', N'CLEANUP_DRAFT', N'Draft', 2, 1),
    (N'PT5A-2026-0009', 'E0A3CAB2-00ED-527D-A932-6831536F5A48', N'CLEANUP_DRAFT', N'Draft', 2, 1),
    (N'PT5A-2026-0010', 'AEE30B7F-C5F1-5A1D-961F-FCE5880AB609', N'CLEANUP_SUBMITTED', N'Submitted', 2, 7),
    (N'PT5A-2026-0011', 'FE1B7EF1-D27E-5274-BB85-1C28481E6239', N'PROTECTED_APPROVED', N'Approved', 2, 7),
    (N'PT5A-2026-0012', '743AA71E-B899-56AF-B1B7-F927277B051C', N'CLEANUP_SUBMITTED', N'Submitted', 2, 1),
    (N'PT5A-2026-0013', '6AB4A07E-C942-59F9-AA86-DA8A13A0BF86', N'PROTECTED_APPROVED', N'Approved', 2, 1),
    (N'PT5A-2026-0014', 'F95A04CE-AD46-555B-A1DE-CF788583EF57', N'CLEANUP_SUBMITTED', N'Submitted', 2, 1),
    (N'PT5A-2026-0015', '1B2F8549-DCE5-55CD-B960-BD0E3A88AE4D', N'CLEANUP_SUBMITTED', N'Submitted', 2, 1);

IF (SELECT COUNT_BIG(*) FROM @DemoInventory) <> 15
    THROW 59105, N'Demo inventory must contain exactly 15 rows', 1;

IF EXISTS (
    SELECT i.proposal_number
    FROM @DemoInventory AS i
    LEFT JOIN pt.pricing_case AS pc
        ON pc.proposal_number = i.proposal_number AND pc.case_id = i.expected_case_id
    WHERE pc.case_id IS NULL
)
    THROW 59106, N'Inventory proposal/case_id mismatch — abort', 1;

IF EXISTS (
    SELECT i.proposal_number
    FROM @DemoInventory AS i
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = i.expected_case_id
    WHERE pc.case_status <> i.expected_case_status
)
    THROW 59107, N'Inventory case_status mismatch — abort', 1;

IF EXISTS (
    SELECT i.expected_case_id
    FROM @DemoInventory AS i
    GROUP BY i.expected_case_id
    HAVING COUNT_BIG(*) > 1
)
    THROW 59108, N'Duplicate expected_case_id in inventory', 1;

IF EXISTS (
    SELECT d.proposal_number
    FROM @DemoInventory AS d
    LEFT JOIN pt.pricing_case AS pc ON pc.case_id = d.expected_case_id
    LEFT JOIN [sandbox_project-track].dbo.salesforce_opportunities AS sf
        ON UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity ID]))), N''))
         = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
    GROUP BY d.proposal_number
    HAVING COUNT_BIG(sf.[Opportunity ID]) <> 1
)
    THROW 59109, N'Each demo case must match exactly one Salesforce opportunity row', 1;

;WITH joined AS (
    SELECT
        i.proposal_number,
        i.expected_case_id AS case_id,
        i.inventory_scope,
        i.expected_resource_rows,
        i.expected_dac_rows,
        wd.draft_id,
        wd.draft_status,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.working_draft AS wd2 WHERE wd2.case_id = i.expected_case_id
        ) AS bigint) AS working_draft_row_count,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.draft_resource AS dr WHERE dr.draft_id = wd.draft_id
        ) AS bigint) AS actual_resource_rows,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.draft_additional_cost AS dac WHERE dac.draft_id = wd.draft_id
        ) AS bigint) AS actual_dac_rows,
        CAST(CASE WHEN EXISTS (
            SELECT 1 FROM pt.pricing_version AS pv
            WHERE pv.case_id = i.expected_case_id AND pv.version_status = N'Approved'
        ) THEN 1 ELSE 0 END AS bit) AS has_approved_pricing_version,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.approval_request AS ar
            INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
            WHERE pv.case_id = i.expected_case_id AND ar.status = N'Pending'
        ) AS bigint) AS pending_approval_count,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.pricing_version AS pv
            WHERE pv.case_id = i.expected_case_id AND pv.version_number = 1 AND pv.version_status = N'Submitted'
        ) AS bigint) AS v1_submitted_count,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.pricing_version AS pv WHERE pv.case_id = i.expected_case_id
        ) AS bigint) AS version_count,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.pricing_version AS pv
            WHERE pv.case_id = i.expected_case_id AND pv.version_status = N'Approved'
        ) AS bigint) AS approved_version_count,
        CAST((
            SELECT COUNT_BIG(*)
            FROM pt.approval_request AS ar
            INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
            WHERE pv.case_id = i.expected_case_id
              AND pv.version_number = 1
              AND ar.status = N'Illustrative'
              AND CHARINDEX(N'PROVISIONAL', CONVERT(nvarchar(max), ar.route_snapshot)) > 0
        ) AS bigint) AS illustrative_provisional_v1_count
    FROM @DemoInventory AS i
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = i.expected_case_id
    INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
),
eligible AS (
    SELECT j.*
    FROM joined AS j
    WHERE j.inventory_scope IN (N'CLEANUP_DRAFT', N'CLEANUP_SUBMITTED')
      AND j.actual_resource_rows = j.expected_resource_rows
      AND j.actual_dac_rows = j.expected_dac_rows
      AND j.working_draft_row_count = 1
      AND j.draft_status = N'Editable'
      AND j.has_approved_pricing_version = 0
      AND j.pending_approval_count = 0
      AND (
            j.inventory_scope = N'CLEANUP_DRAFT'
            OR (
                j.inventory_scope = N'CLEANUP_SUBMITTED'
                AND j.v1_submitted_count = 1
                AND j.version_count = 1
                AND j.illustrative_provisional_v1_count = 1
                AND j.approved_version_count = 0
            )
      )
)
SELECT
    e.proposal_number,
    e.case_id,
    e.draft_id,
    e.inventory_scope,
    e.actual_resource_rows AS draft_resource_rows,
    e.actual_dac_rows AS draft_additional_cost_rows
INTO #EligiblePreview
FROM eligible AS e;

SELECT COUNT_BIG(*) AS eligible_case_count FROM #EligiblePreview;
SELECT
    ISNULL(SUM(draft_resource_rows), 0) AS total_draft_resource_deletes,
    ISNULL(SUM(draft_additional_cost_rows), 0) AS total_draft_additional_cost_deletes
FROM #EligiblePreview;

IF (SELECT COUNT_BIG(*) FROM #EligiblePreview) <> @ExpectedEligibleCaseCount
    THROW 59114, N'Eligible case count differs from @ExpectedEligibleCaseCount=11', 1;

IF (SELECT ISNULL(SUM(draft_resource_rows), 0) FROM #EligiblePreview) <> @ExpectedDraftResourceDeletes
    THROW 59115, N'Resource delete count differs from @ExpectedDraftResourceDeletes=25', 1;

IF (SELECT ISNULL(SUM(draft_additional_cost_rows), 0) FROM #EligiblePreview) <> @ExpectedDraftAdditionalCostDeletes
    THROW 59116, N'DAC delete count differs from @ExpectedDraftAdditionalCostDeletes=17', 1;

IF EXISTS (
    SELECT 1
    FROM pt.draft_resource AS dr
    INNER JOIN #EligiblePreview AS ep ON ep.draft_id = dr.draft_id
    INNER JOIN pt.hr_cost_request AS h ON h.draft_resource_id = dr.draft_resource_id
)
    THROW 59117, N'HR cost request references target draft_resource — abort', 1;

IF EXISTS (
    SELECT 1
    FROM pt.draft_resource AS dr
    INNER JOIN #EligiblePreview AS ep ON ep.draft_id = dr.draft_id
    INNER JOIN pt.scenario_resource AS sr ON sr.source_draft_resource_id = dr.draft_resource_id
)
    THROW 59118, N'Scenario resource linked to target draft_resource — abort', 1;

IF EXISTS (SELECT 1 FROM pt.master_cost_rate WHERE cost_per_hour IS NULL)
    THROW 59119, N'master_cost_rate has NULL cost_per_hour before apply', 1;

IF EXISTS (SELECT 1 FROM pt.master_cost_rate WHERE cost_per_hour <= 0)
    THROW 59123, N'master_cost_rate has zero or negative cost_per_hour before apply', 1;

IF (SELECT COUNT_BIG(*) FROM pt.master_cost_rate) <> 96
    THROW 59120, N'master_cost_rate row count must be 96 before apply', 1;

IF EXISTS (
    SELECT delivery_side, category_snapshot, role_ref, experience_snapshot
    FROM pt.master_cost_rate
    GROUP BY delivery_side, category_snapshot, role_ref, experience_snapshot
    HAVING COUNT(*) > 1
)
    THROW 59121, N'master_cost_rate duplicate combination detected', 1;

IF (
    SELECT COUNT_BIG(*)
    FROM (
        SELECT DISTINCT delivery_side, category_snapshot, role_ref, experience_snapshot
        FROM pt.master_cost_rate
    ) AS keys_only
) <> 96
    THROW 59124, N'master_cost_rate must contain exactly 96 distinct Live combinations before apply', 1;

DECLARE @PreservationReport TABLE (
    preservation_domain nvarchar(100) NOT NULL PRIMARY KEY,
    preservation_status nvarchar(32) NOT NULL,
    table_checked nvarchar(128) NULL,
    comparison_method nvarchar(64) NULL,
    notes nvarchar(256) NULL
);

IF @ConfirmApply = 0
BEGIN
    PRINT N'Preview only — set @ConfirmApply = 1 for transactional dry-run or commit.';
    RETURN;
END;

BEGIN TRY
    BEGIN TRANSACTION;

    DECLARE @AllDemo TABLE (case_id uniqueidentifier NOT NULL PRIMARY KEY, proposal_number nvarchar(64) NOT NULL);
    INSERT INTO @AllDemo (case_id, proposal_number)
    SELECT i.expected_case_id, i.proposal_number
    FROM @DemoInventory AS i
    INNER JOIN pt.pricing_case AS pc WITH (UPDLOCK, HOLDLOCK) ON pc.case_id = i.expected_case_id;

    DECLARE @MutationTargets TABLE (
        proposal_number nvarchar(64) NOT NULL,
        case_id uniqueidentifier NOT NULL,
        draft_id uniqueidentifier NOT NULL,
        expected_resource_rows int NOT NULL,
        expected_dac_rows int NOT NULL,
        PRIMARY KEY (draft_id)
    );

    INSERT INTO @MutationTargets (proposal_number, case_id, draft_id, expected_resource_rows, expected_dac_rows)
    SELECT
        i.proposal_number,
        i.expected_case_id,
        wd.draft_id,
        i.expected_resource_rows,
        i.expected_dac_rows
    FROM @DemoInventory AS i
    INNER JOIN pt.pricing_case AS pc WITH (UPDLOCK, HOLDLOCK)
        ON pc.case_id = i.expected_case_id AND pc.proposal_number = i.proposal_number
    INNER JOIN pt.working_draft AS wd WITH (UPDLOCK, HOLDLOCK) ON wd.case_id = pc.case_id
    WHERE i.inventory_scope IN (N'CLEANUP_DRAFT', N'CLEANUP_SUBMITTED')
      AND pc.case_status = i.expected_case_status
      AND wd.draft_status = N'Editable'
      AND (
            SELECT COUNT_BIG(*) FROM pt.working_draft AS wd2 WHERE wd2.case_id = pc.case_id
      ) = 1
      AND NOT EXISTS (
          SELECT 1 FROM pt.pricing_version AS pv
          WHERE pv.case_id = pc.case_id AND pv.version_status = N'Approved'
      )
      AND NOT EXISTS (
          SELECT 1
          FROM pt.approval_request AS ar
          INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
          WHERE pv.case_id = pc.case_id AND ar.status = N'Pending'
      )
      AND (
            i.inventory_scope = N'CLEANUP_DRAFT'
            OR (
                i.inventory_scope = N'CLEANUP_SUBMITTED'
                AND (
                    SELECT COUNT_BIG(*) FROM pt.pricing_version AS pv WHERE pv.case_id = pc.case_id
                ) = 1
                AND EXISTS (
                    SELECT 1 FROM pt.pricing_version AS pv
                    WHERE pv.case_id = pc.case_id AND pv.version_number = 1 AND pv.version_status = N'Submitted'
                )
                AND (
                    SELECT COUNT_BIG(*)
                    FROM pt.approval_request AS ar
                    INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
                    WHERE pv.case_id = pc.case_id
                      AND pv.version_number = 1
                      AND ar.status = N'Illustrative'
                      AND CHARINDEX(N'PROVISIONAL', CONVERT(nvarchar(max), ar.route_snapshot)) > 0
                ) = 1
                AND NOT EXISTS (
                    SELECT 1
                    FROM pt.approval_request AS ar
                    INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
                    WHERE pv.case_id = pc.case_id
                      AND NOT (
                          pv.version_number = 1
                          AND ar.status = N'Illustrative'
                          AND CHARINDEX(N'PROVISIONAL', CONVERT(nvarchar(max), ar.route_snapshot)) > 0
                      )
                )
            )
      );

    IF (SELECT COUNT_BIG(*) FROM @MutationTargets) <> @ExpectedEligibleCaseCount
        THROW 59130, N'Locked mutation target count mismatch', 1;

    IF EXISTS (
        SELECT ep.draft_id
        FROM #EligiblePreview AS ep
        FULL OUTER JOIN @MutationTargets AS mt ON mt.draft_id = ep.draft_id
        WHERE ep.draft_id IS NULL OR mt.draft_id IS NULL
    )
        THROW 59135, N'Transactional eligibility drift vs preflight #EligiblePreview', 1;

    IF EXISTS (
        SELECT mt.proposal_number
        FROM @MutationTargets AS mt
        INNER JOIN pt.pricing_case AS pc ON pc.case_id = mt.case_id
        LEFT JOIN [sandbox_project-track].dbo.salesforce_opportunities AS sf
            ON UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity ID]))), N''))
             = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
        GROUP BY mt.proposal_number
        HAVING COUNT_BIG(sf.[Opportunity ID]) <> 1
    )
        THROW 59136, N'Salesforce match invalid for locked mutation target', 1;

    IF EXISTS (
        SELECT mt.draft_id, mt.expected_resource_rows
        FROM @MutationTargets AS mt
        LEFT JOIN pt.draft_resource AS dr ON dr.draft_id = mt.draft_id
        GROUP BY mt.draft_id, mt.expected_resource_rows
        HAVING COUNT_BIG(dr.draft_resource_id) <> mt.expected_resource_rows
    )
        THROW 59131, N'Per-case draft_resource count mismatch under lock', 1;

    IF EXISTS (
        SELECT mt.draft_id, mt.expected_dac_rows
        FROM @MutationTargets AS mt
        LEFT JOIN pt.draft_additional_cost AS dac ON dac.draft_id = mt.draft_id
        GROUP BY mt.draft_id, mt.expected_dac_rows
        HAVING COUNT_BIG(dac.draft_cost_id) <> mt.expected_dac_rows
    )
        THROW 59132, N'Per-case draft_additional_cost count mismatch under lock', 1;

    IF EXISTS (
        SELECT 1
        FROM pt.draft_resource AS dr
        INNER JOIN @MutationTargets AS mt ON mt.draft_id = dr.draft_id
        INNER JOIN pt.hr_cost_request AS h ON h.draft_resource_id = dr.draft_resource_id
    )
        THROW 59133, N'HR dependency detected under transaction lock', 1;

    IF EXISTS (
        SELECT 1
        FROM pt.draft_resource AS dr
        INNER JOIN @MutationTargets AS mt ON mt.draft_id = dr.draft_id
        INNER JOIN pt.scenario_resource AS sr ON sr.source_draft_resource_id = dr.draft_resource_id
    )
        THROW 59134, N'Scenario draft-resource link detected under lock', 1;

    DECLARE @HasVersionCola bit = CASE WHEN OBJECT_ID(N'pt.version_cola', N'U') IS NOT NULL THEN 1 ELSE 0 END;
    DECLARE @HasApprovalDecision bit = CASE WHEN OBJECT_ID(N'pt.approval_decision', N'U') IS NOT NULL THEN 1 ELSE 0 END;
    DECLARE @HasMasterPrice bit = CASE WHEN COL_LENGTH(N'pt.master_cost_rate', N'price_per_hour') IS NOT NULL THEN 1 ELSE 0 END;

    IF OBJECT_ID(N'pt.version_financial_result', N'U') IS NULL
        THROW 59201, N'pt.version_financial_result required for preservation checks', 1;
    IF OBJECT_ID(N'pt.version_provisional_result', N'U') IS NULL
        THROW 59202, N'pt.version_provisional_result required for preservation checks', 1;
    IF OBJECT_ID(N'pt.approval_step', N'U') IS NULL
        THROW 59203, N'pt.approval_step required for preservation checks', 1;
    IF OBJECT_ID(N'pt.scenario_result', N'U') IS NULL
        THROW 59204, N'pt.scenario_result required for preservation checks', 1;
    IF OBJECT_ID(N'pt.scenario_additional_cost', N'U') IS NULL
        THROW 59205, N'pt.scenario_additional_cost required for preservation checks', 1;
    IF OBJECT_ID(N'pt.additional_cost_type', N'U') IS NULL
        THROW 59206, N'pt.additional_cost_type required for preservation checks', 1;
    IF OBJECT_ID(N'pt.version_resource', N'U') IS NULL
        THROW 59207, N'pt.version_resource required for preservation checks', 1;
    IF OBJECT_ID(N'pt.version_additional_cost', N'U') IS NULL
        THROW 59208, N'pt.version_additional_cost required for preservation checks', 1;

    DECLARE @ProtectedScope TABLE (case_id uniqueidentifier NOT NULL PRIMARY KEY);
    INSERT INTO @ProtectedScope (case_id)
    SELECT expected_case_id FROM @DemoInventory WHERE inventory_scope = N'PROTECTED_APPROVED';

    SELECT TOP (0) pc.*
    INTO #PcBaseline
    FROM pt.pricing_case AS pc;

    INSERT INTO #PcBaseline
    SELECT pc.*
    FROM pt.pricing_case AS pc WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @AllDemo AS ad ON ad.case_id = pc.case_id;

    SELECT
        wd.draft_id, wd.case_id, wd.draft_status, wd.vertical, wd.currency_code, wd.hours_per_month,
        wd.bench_loading_pct, wd.discount_pct, wd.calculation_revision, wd.applied_scenario_id,
        wd.saved_at, wd.saved_by, wd.saved_revision, wd.updated_at
    INTO #WdBaselineProtected
    FROM pt.working_draft AS wd WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @ProtectedScope AS ps ON ps.case_id = wd.case_id;

    SELECT TOP (0) dr.*
    INTO #DrBaselineProtected
    FROM pt.draft_resource AS dr;

    INSERT INTO #DrBaselineProtected
    SELECT dr.*
    FROM pt.draft_resource AS dr WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN pt.working_draft AS wd ON wd.draft_id = dr.draft_id
    INNER JOIN @ProtectedScope AS ps ON ps.case_id = wd.case_id;

    SELECT TOP (0) dac.*
    INTO #DacBaselineProtected
    FROM pt.draft_additional_cost AS dac;

    INSERT INTO #DacBaselineProtected
    SELECT dac.*
    FROM pt.draft_additional_cost AS dac WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN pt.working_draft AS wd ON wd.draft_id = dac.draft_id
    INNER JOIN @ProtectedScope AS ps ON ps.case_id = wd.case_id;

    SELECT
        wd.draft_id, wd.case_id, wd.draft_status, wd.vertical, wd.currency_code, wd.hours_per_month,
        wd.bench_loading_pct, wd.discount_pct, wd.calculation_revision, wd.applied_scenario_id
    INTO #WdConfigBaselineMutation
    FROM pt.working_draft AS wd WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @MutationTargets AS mt ON mt.draft_id = wd.draft_id;

    SELECT TOP (0) pv.*
    INTO #PvBaseline
    FROM pt.pricing_version AS pv;

    INSERT INTO #PvBaseline
    SELECT pv.*
    FROM pt.pricing_version AS pv WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @AllDemo AS ad ON ad.case_id = pv.case_id;

    SELECT TOP (0) vfr.*
    INTO #VfrBaseline
    FROM pt.version_financial_result AS vfr;

    INSERT INTO #VfrBaseline
    SELECT vfr.*
    FROM pt.version_financial_result AS vfr WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN #PvBaseline AS pb ON pb.version_id = vfr.version_id;

    SELECT TOP (0) vpr.*
    INTO #VprBaseline
    FROM pt.version_provisional_result AS vpr;

    INSERT INTO #VprBaseline
    SELECT vpr.*
    FROM pt.version_provisional_result AS vpr WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN #PvBaseline AS pb ON pb.version_id = vpr.version_id;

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

    SELECT TOP (0) vr.*
    INTO #VrBaseline
    FROM pt.version_resource AS vr;

    INSERT INTO #VrBaseline
    SELECT vr.*
    FROM pt.version_resource AS vr WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN #PvBaseline AS pb ON pb.version_id = vr.version_id;

    SELECT TOP (0) vac.*
    INTO #VacBaseline
    FROM pt.version_additional_cost AS vac;

    INSERT INTO #VacBaseline
    SELECT vac.*
    FROM pt.version_additional_cost AS vac WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN #PvBaseline AS pb ON pb.version_id = vac.version_id;

    SELECT TOP (0) ar.*
    INTO #ArBaseline
    FROM pt.approval_request AS ar;

    INSERT INTO #ArBaseline
    SELECT ar.*
    FROM pt.approval_request AS ar WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN #PvBaseline AS pb ON pb.version_id = ar.version_id;

    SELECT TOP (0) s.*
    INTO #AsBaseline
    FROM pt.approval_step AS s;

    INSERT INTO #AsBaseline
    SELECT s.*
    FROM pt.approval_step AS s WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN #ArBaseline AS arb ON arb.approval_request_id = s.approval_request_id;

    IF @HasApprovalDecision = 1
    BEGIN
        SELECT TOP (0) d.*
        INTO #AdBaseline
        FROM pt.approval_decision AS d;

        INSERT INTO #AdBaseline
        SELECT d.*
        FROM pt.approval_decision AS d WITH (UPDLOCK, HOLDLOCK)
        INNER JOIN #AsBaseline AS ast ON ast.step_id = d.step_id;
    END;

    SELECT TOP (0) ps.*
    INTO #PsBaseline
    FROM pt.pricing_scenario AS ps;

    INSERT INTO #PsBaseline
    SELECT ps.*
    FROM pt.pricing_scenario AS ps WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @AllDemo AS ad ON ad.case_id = ps.case_id;

    SELECT TOP (0) sres.*
    INTO #SresBaseline
    FROM pt.scenario_resource AS sres;

    INSERT INTO #SresBaseline
    SELECT sres.*
    FROM pt.scenario_resource AS sres WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN #PsBaseline AS psb ON psb.scenario_id = sres.scenario_id;

    SELECT TOP (0) srf.*
    INTO #SrfBaseline
    FROM pt.scenario_result AS srf;

    INSERT INTO #SrfBaseline
    SELECT srf.*
    FROM pt.scenario_result AS srf WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN #PsBaseline AS psb ON psb.scenario_id = srf.scenario_id;

    SELECT TOP (0) sac.*
    INTO #SacBaseline
    FROM pt.scenario_additional_cost AS sac;

    INSERT INTO #SacBaseline
    SELECT sac.*
    FROM pt.scenario_additional_cost AS sac WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN #PsBaseline AS psb ON psb.scenario_id = sac.scenario_id;

    SELECT TOP (0) h.*
    INTO #HrBaseline
    FROM pt.hr_cost_request AS h;

    INSERT INTO #HrBaseline
    SELECT h.*
    FROM pt.hr_cost_request AS h WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @AllDemo AS ad ON ad.case_id = h.case_id;

    DECLARE @HasCaseEvent bit = CASE WHEN OBJECT_ID(N'pt.case_event', N'U') IS NOT NULL THEN 1 ELSE 0 END;

    IF @HasCaseEvent = 1
    BEGIN
        SELECT TOP (0) ce.*
        INTO #CeBaseline
        FROM pt.case_event AS ce;

        INSERT INTO #CeBaseline
        SELECT ce.*
        FROM pt.case_event AS ce WITH (UPDLOCK, HOLDLOCK)
        INNER JOIN @AllDemo AS ad ON ad.case_id = ce.case_id;
    END;

    SELECT TOP (0) t.*
    INTO #ActBaseline
    FROM pt.additional_cost_type AS t;

    INSERT INTO #ActBaseline
    SELECT t.*
    FROM pt.additional_cost_type AS t WITH (UPDLOCK, HOLDLOCK)
    WHERE t.cost_code IN (N'PT5B_1', N'PT5B_2', N'PT5B_3', N'PT5B_4');

    SELECT TOP (0) m.*
    INTO #MasterCostBaseline
    FROM pt.master_cost_rate AS m;

    INSERT INTO #MasterCostBaseline
    SELECT m.*
    FROM pt.master_cost_rate AS m WITH (UPDLOCK, HOLDLOCK);

    DELETE dr
    FROM pt.draft_resource AS dr
    INNER JOIN @MutationTargets AS mt ON mt.draft_id = dr.draft_id;

    IF @@ROWCOUNT <> @ExpectedDraftResourceDeletes
        THROW 59140, N'draft_resource DELETE rowcount unexpected', 1;

    DELETE dac
    FROM pt.draft_additional_cost AS dac
    INNER JOIN @MutationTargets AS mt ON mt.draft_id = dac.draft_id;

    IF @@ROWCOUNT <> @ExpectedDraftAdditionalCostDeletes
        THROW 59141, N'draft_additional_cost DELETE rowcount unexpected', 1;

    UPDATE wd
    SET saved_at = NULL, saved_by = NULL, saved_revision = NULL, updated_at = SYSUTCDATETIME()
    FROM pt.working_draft AS wd
    INNER JOIN @MutationTargets AS mt ON mt.draft_id = wd.draft_id;

    IF @@ROWCOUNT <> @ExpectedEligibleCaseCount
        THROW 59142, N'working_draft metadata reset rowcount must be 11', 1;

    IF EXISTS (
        SELECT 1 FROM pt.draft_resource AS dr INNER JOIN @MutationTargets AS mt ON mt.draft_id = dr.draft_id
    )
        THROW 59143, N'draft_resource remains on mutation targets', 1;

    IF EXISTS (
        SELECT 1 FROM pt.draft_additional_cost AS dac INNER JOIN @MutationTargets AS mt ON mt.draft_id = dac.draft_id
    )
        THROW 59144, N'draft_additional_cost remains on mutation targets', 1;

    IF EXISTS (
        SELECT 1 FROM pt.working_draft AS wd
        INNER JOIN @MutationTargets AS mt ON mt.draft_id = wd.draft_id
        WHERE wd.saved_at IS NOT NULL OR wd.saved_by IS NOT NULL OR wd.saved_revision IS NOT NULL
    )
        THROW 59145, N'saved calculation metadata still present on mutation targets', 1;

    IF EXISTS (
        SELECT draft_id, draft_status, vertical, currency_code, hours_per_month, bench_loading_pct, discount_pct,
               calculation_revision, applied_scenario_id
        FROM #WdConfigBaselineMutation
        EXCEPT
        SELECT wd.draft_id, wd.draft_status, wd.vertical, wd.currency_code, wd.hours_per_month, wd.bench_loading_pct,
               wd.discount_pct, wd.calculation_revision, wd.applied_scenario_id
        FROM pt.working_draft AS wd
        INNER JOIN @MutationTargets AS mt ON mt.draft_id = wd.draft_id
    )
    OR EXISTS (
        SELECT wd.draft_id, wd.draft_status, wd.vertical, wd.currency_code, wd.hours_per_month, wd.bench_loading_pct,
               wd.discount_pct, wd.calculation_revision, wd.applied_scenario_id
        FROM pt.working_draft AS wd
        INNER JOIN @MutationTargets AS mt ON mt.draft_id = wd.draft_id
        EXCEPT
        SELECT draft_id, draft_status, vertical, currency_code, hours_per_month, bench_loading_pct, discount_pct,
               calculation_revision, applied_scenario_id
        FROM #WdConfigBaselineMutation
    )
        THROW 59146, N'working_draft configuration changed on mutation targets', 1;

    INSERT INTO @PreservationReport (preservation_domain, preservation_status, table_checked, comparison_method, notes)
    VALUES (N'target_working_draft_configuration', N'PASS', N'pt.working_draft', N'column-wise equality', N'11 mutation targets — config only; saved_* cleared');

    IF EXISTS (
        SELECT * FROM #PcBaseline
        EXCEPT
        SELECT pc.*
        FROM pt.pricing_case AS pc
        INNER JOIN @AllDemo AS ad ON ad.case_id = pc.case_id
    )
    OR EXISTS (
        SELECT pc.*
        FROM pt.pricing_case AS pc
        INNER JOIN @AllDemo AS ad ON ad.case_id = pc.case_id
        EXCEPT
        SELECT * FROM #PcBaseline
    )
        THROW 59147, N'pricing_case baseline changed in demo scope', 1;

    INSERT INTO @PreservationReport
    VALUES (N'pricing_case_all_demo', N'PASS', N'pt.pricing_case', N'bidirectional EXCEPT *', N'15 cases');

    IF EXISTS (
        SELECT draft_id, case_id, draft_status, vertical, currency_code, hours_per_month, bench_loading_pct, discount_pct,
               calculation_revision, applied_scenario_id, saved_at, saved_by, saved_revision, updated_at
        FROM #WdBaselineProtected
        EXCEPT
        SELECT wd.draft_id, wd.case_id, wd.draft_status, wd.vertical, wd.currency_code, wd.hours_per_month, wd.bench_loading_pct,
               wd.discount_pct, wd.calculation_revision, wd.applied_scenario_id, wd.saved_at, wd.saved_by, wd.saved_revision, wd.updated_at
        FROM pt.working_draft AS wd
        INNER JOIN @ProtectedScope AS ps ON ps.case_id = wd.case_id
    )
    OR EXISTS (
        SELECT wd.draft_id, wd.case_id, wd.draft_status, wd.vertical, wd.currency_code, wd.hours_per_month, wd.bench_loading_pct,
               wd.discount_pct, wd.calculation_revision, wd.applied_scenario_id, wd.saved_at, wd.saved_by, wd.saved_revision, wd.updated_at
        FROM pt.working_draft AS wd
        INNER JOIN @ProtectedScope AS ps ON ps.case_id = wd.case_id
        EXCEPT
        SELECT draft_id, case_id, draft_status, vertical, currency_code, hours_per_month, bench_loading_pct, discount_pct,
               calculation_revision, applied_scenario_id, saved_at, saved_by, saved_revision, updated_at
        FROM #WdBaselineProtected
    )
        THROW 59148, N'protected working_draft baseline changed', 1;

    IF EXISTS (
        SELECT * FROM #DrBaselineProtected
        EXCEPT
        SELECT dr.*
        FROM pt.draft_resource AS dr
        INNER JOIN pt.working_draft AS wd ON wd.draft_id = dr.draft_id
        INNER JOIN @ProtectedScope AS ps ON ps.case_id = wd.case_id
    )
    OR EXISTS (
        SELECT dr.*
        FROM pt.draft_resource AS dr
        INNER JOIN pt.working_draft AS wd ON wd.draft_id = dr.draft_id
        INNER JOIN @ProtectedScope AS ps ON ps.case_id = wd.case_id
        EXCEPT
        SELECT * FROM #DrBaselineProtected
    )
        THROW 59149, N'protected draft_resource baseline changed', 1;

    IF EXISTS (
        SELECT * FROM #DacBaselineProtected
        EXCEPT
        SELECT dac.*
        FROM pt.draft_additional_cost AS dac
        INNER JOIN pt.working_draft AS wd ON wd.draft_id = dac.draft_id
        INNER JOIN @ProtectedScope AS ps ON ps.case_id = wd.case_id
    )
    OR EXISTS (
        SELECT dac.*
        FROM pt.draft_additional_cost AS dac
        INNER JOIN pt.working_draft AS wd ON wd.draft_id = dac.draft_id
        INNER JOIN @ProtectedScope AS ps ON ps.case_id = wd.case_id
        EXCEPT
        SELECT * FROM #DacBaselineProtected
    )
        THROW 59150, N'protected draft_additional_cost baseline changed', 1;

    INSERT INTO @PreservationReport
    VALUES (N'protected_approved_cases', N'PASS', N'pt.working_draft;pt.draft_resource;pt.draft_additional_cost', N'bidirectional EXCEPT', N'0001,0002,0011,0013');

    IF EXISTS (
        SELECT * FROM #PvBaseline
        EXCEPT
        SELECT pv.*
        FROM pt.pricing_version AS pv
        INNER JOIN @AllDemo AS ad ON ad.case_id = pv.case_id
    )
    OR EXISTS (
        SELECT pv.*
        FROM pt.pricing_version AS pv
        INNER JOIN @AllDemo AS ad ON ad.case_id = pv.case_id
        EXCEPT
        SELECT * FROM #PvBaseline
    )
        THROW 59151, N'pricing_version baseline changed in demo scope', 1;

    INSERT INTO @PreservationReport VALUES (N'historical_pricing_versions', N'PASS', N'pt.pricing_version', N'bidirectional EXCEPT *', NULL);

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
        THROW 59152, N'version_financial_result baseline changed in demo scope', 1;

    INSERT INTO @PreservationReport VALUES (N'version_financial_results', N'PASS', N'pt.version_financial_result', N'bidirectional EXCEPT *', NULL);

    IF EXISTS (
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
        THROW 59160, N'version_provisional_result baseline changed in demo scope', 1;

    INSERT INTO @PreservationReport VALUES (N'version_provisional_results', N'PASS', N'pt.version_provisional_result', N'bidirectional EXCEPT *', NULL);

    IF @HasVersionCola = 1
    BEGIN
        IF EXISTS (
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
            THROW 59161, N'version_cola baseline changed in demo scope', 1;

        INSERT INTO @PreservationReport VALUES (N'version_cola', N'PASS', N'pt.version_cola', N'bidirectional EXCEPT *', NULL);
    END
    ELSE
        INSERT INTO @PreservationReport VALUES (N'version_cola', N'SKIPPED_ABSENT', NULL, NULL, N'pt.version_cola not deployed');

    IF EXISTS (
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
        THROW 59162, N'version_resource baseline changed in demo scope', 1;

    INSERT INTO @PreservationReport VALUES (N'version_resource_snapshots', N'PASS', N'pt.version_resource', N'bidirectional EXCEPT *', NULL);

    IF EXISTS (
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
        THROW 59163, N'version_additional_cost baseline changed in demo scope', 1;

    INSERT INTO @PreservationReport VALUES (N'version_additional_cost_snapshots', N'PASS', N'pt.version_additional_cost', N'bidirectional EXCEPT *', NULL);

    IF EXISTS (
        SELECT * FROM #ArBaseline
        EXCEPT
        SELECT ar.*
        FROM pt.approval_request AS ar
        INNER JOIN #PvBaseline AS pb ON pb.version_id = ar.version_id
    )
    OR EXISTS (
        SELECT ar.*
        FROM pt.approval_request AS ar
        INNER JOIN #PvBaseline AS pb ON pb.version_id = ar.version_id
        EXCEPT
        SELECT * FROM #ArBaseline
    )
        THROW 59164, N'approval_request baseline changed in demo scope', 1;

    INSERT INTO @PreservationReport VALUES (N'approval_requests', N'PASS', N'pt.approval_request', N'bidirectional EXCEPT *', NULL);

    IF EXISTS (
        SELECT * FROM #AsBaseline
        EXCEPT
        SELECT s.*
        FROM pt.approval_step AS s
        INNER JOIN #ArBaseline AS arb ON arb.approval_request_id = s.approval_request_id
    )
    OR EXISTS (
        SELECT s.*
        FROM pt.approval_step AS s
        INNER JOIN #ArBaseline AS arb ON arb.approval_request_id = s.approval_request_id
        EXCEPT
        SELECT * FROM #AsBaseline
    )
        THROW 59165, N'approval_step baseline changed in demo scope', 1;

    INSERT INTO @PreservationReport VALUES (N'approval_steps', N'PASS', N'pt.approval_step', N'bidirectional EXCEPT *', NULL);

    IF @HasApprovalDecision = 1
    BEGIN
        IF EXISTS (
            SELECT * FROM #AdBaseline
            EXCEPT
            SELECT d.*
            FROM pt.approval_decision AS d
            INNER JOIN #AsBaseline AS ast ON ast.step_id = d.step_id
        )
        OR EXISTS (
            SELECT d.*
            FROM pt.approval_decision AS d
            INNER JOIN #AsBaseline AS ast ON ast.step_id = d.step_id
            EXCEPT
            SELECT * FROM #AdBaseline
        )
            THROW 59166, N'approval_decision baseline changed in demo scope', 1;

        INSERT INTO @PreservationReport VALUES (N'approval_decisions', N'PASS', N'pt.approval_decision', N'bidirectional EXCEPT *', NULL);
    END
    ELSE
        INSERT INTO @PreservationReport VALUES (N'approval_decisions', N'SKIPPED_ABSENT', NULL, NULL, N'pt.approval_decision not deployed');

    IF EXISTS (
        SELECT * FROM #PsBaseline
        EXCEPT
        SELECT ps.*
        FROM pt.pricing_scenario AS ps
        INNER JOIN @AllDemo AS ad ON ad.case_id = ps.case_id
    )
    OR EXISTS (
        SELECT ps.*
        FROM pt.pricing_scenario AS ps
        INNER JOIN @AllDemo AS ad ON ad.case_id = ps.case_id
        EXCEPT
        SELECT * FROM #PsBaseline
    )
        THROW 59167, N'pricing_scenario baseline changed in demo scope', 1;

    INSERT INTO @PreservationReport VALUES (N'scenario_headers', N'PASS', N'pt.pricing_scenario', N'bidirectional EXCEPT *', N'includes soft-deleted');

    IF EXISTS (
        SELECT * FROM #SresBaseline
        EXCEPT
        SELECT sres.*
        FROM pt.scenario_resource AS sres
        INNER JOIN #PsBaseline AS psb ON psb.scenario_id = sres.scenario_id
    )
    OR EXISTS (
        SELECT sres.*
        FROM pt.scenario_resource AS sres
        INNER JOIN #PsBaseline AS psb ON psb.scenario_id = sres.scenario_id
        EXCEPT
        SELECT * FROM #SresBaseline
    )
        THROW 59168, N'scenario_resource baseline changed in demo scope', 1;

    INSERT INTO @PreservationReport VALUES (N'scenario_resource_snapshots', N'PASS', N'pt.scenario_resource', N'bidirectional EXCEPT *', NULL);

    IF EXISTS (
        SELECT * FROM #SrfBaseline
        EXCEPT
        SELECT srf.*
        FROM pt.scenario_result AS srf
        INNER JOIN #PsBaseline AS psb ON psb.scenario_id = srf.scenario_id
    )
    OR EXISTS (
        SELECT srf.*
        FROM pt.scenario_result AS srf
        INNER JOIN #PsBaseline AS psb ON psb.scenario_id = srf.scenario_id
        EXCEPT
        SELECT * FROM #SrfBaseline
    )
        THROW 59169, N'scenario_result baseline changed in demo scope', 1;

    INSERT INTO @PreservationReport VALUES (N'scenario_financial_results', N'PASS', N'pt.scenario_result', N'bidirectional EXCEPT *', N'bench/discount/COLA snapshots on scenario_result');

    INSERT INTO @PreservationReport
    VALUES (
        N'scenario_assumption_snapshots',
        N'SKIPPED_NO_TABLE',
        NULL,
        NULL,
        N'No pt.scenario_assumption in deployed schema; assumptions preserved via pt.scenario_result rows'
    );

    IF EXISTS (
        SELECT * FROM #SacBaseline
        EXCEPT
        SELECT sac.*
        FROM pt.scenario_additional_cost AS sac
        INNER JOIN #PsBaseline AS psb ON psb.scenario_id = sac.scenario_id
    )
    OR EXISTS (
        SELECT sac.*
        FROM pt.scenario_additional_cost AS sac
        INNER JOIN #PsBaseline AS psb ON psb.scenario_id = sac.scenario_id
        EXCEPT
        SELECT * FROM #SacBaseline
    )
        THROW 59170, N'scenario_additional_cost baseline changed in demo scope', 1;

    INSERT INTO @PreservationReport VALUES (N'scenario_additional_cost_snapshots', N'PASS', N'pt.scenario_additional_cost', N'bidirectional EXCEPT *', NULL);

    IF EXISTS (
        SELECT * FROM #HrBaseline
        EXCEPT
        SELECT h.*
        FROM pt.hr_cost_request AS h
        INNER JOIN @AllDemo AS ad ON ad.case_id = h.case_id
    )
    OR EXISTS (
        SELECT h.*
        FROM pt.hr_cost_request AS h
        INNER JOIN @AllDemo AS ad ON ad.case_id = h.case_id
        EXCEPT
        SELECT * FROM #HrBaseline
    )
        THROW 59171, N'hr_cost_request baseline changed in demo scope', 1;

    INSERT INTO @PreservationReport VALUES (N'hr_cost_requests', N'PASS', N'pt.hr_cost_request', N'bidirectional EXCEPT *', N'demo case_id scope');

    IF @HasCaseEvent = 1
    BEGIN
        IF EXISTS (
            SELECT * FROM #CeBaseline
            EXCEPT
            SELECT ce.*
            FROM pt.case_event AS ce
            INNER JOIN @AllDemo AS ad ON ad.case_id = ce.case_id
        )
        OR EXISTS (
            SELECT ce.*
            FROM pt.case_event AS ce
            INNER JOIN @AllDemo AS ad ON ad.case_id = ce.case_id
            EXCEPT
            SELECT * FROM #CeBaseline
        )
            THROW 59174, N'case_event baseline changed in demo scope', 1;

        INSERT INTO @PreservationReport VALUES (N'case_events', N'PASS', N'pt.case_event', N'bidirectional EXCEPT *', N'15 demo cases');
    END
    ELSE
        INSERT INTO @PreservationReport VALUES (N'case_events', N'SKIPPED_ABSENT', NULL, NULL, N'pt.case_event not deployed');

    IF EXISTS (
        SELECT * FROM #ActBaseline
        EXCEPT
        SELECT t.*
        FROM pt.additional_cost_type AS t
        WHERE t.cost_code IN (N'PT5B_1', N'PT5B_2', N'PT5B_3', N'PT5B_4')
    )
    OR EXISTS (
        SELECT t.*
        FROM pt.additional_cost_type AS t
        WHERE t.cost_code IN (N'PT5B_1', N'PT5B_2', N'PT5B_3', N'PT5B_4')
        EXCEPT
        SELECT * FROM #ActBaseline
    )
        THROW 59172, N'additional_cost_type catalog baseline changed', 1;

    INSERT INTO @PreservationReport VALUES (N'additional_cost_catalog', N'PASS', N'pt.additional_cost_type', N'bidirectional EXCEPT *', N'PT5B_1–PT5B_4');

    IF EXISTS (SELECT 1 FROM pt.master_cost_rate WHERE cost_per_hour IS NULL)
        OR EXISTS (SELECT 1 FROM pt.master_cost_rate WHERE cost_per_hour <= 0)
        OR (SELECT COUNT_BIG(*) FROM pt.master_cost_rate) <> 96
        OR (
            SELECT COUNT_BIG(*)
            FROM (
                SELECT DISTINCT delivery_side, category_snapshot, role_ref, experience_snapshot
                FROM pt.master_cost_rate
            ) AS keys_after
        ) <> 96
        OR EXISTS (
            SELECT delivery_side, category_snapshot, role_ref, experience_snapshot
            FROM pt.master_cost_rate
            GROUP BY delivery_side, category_snapshot, role_ref, experience_snapshot
            HAVING COUNT(*) > 1
        )
        THROW 59157, N'master_cost_rate integrity check failed after mutations', 1;

    IF @HasMasterPrice = 1 AND EXISTS (SELECT 1 FROM pt.master_cost_rate WHERE price_per_hour IS NULL)
        THROW 59173, N'master_cost_rate price_per_hour NULL after mutations', 1;

    IF EXISTS (
        SELECT * FROM #MasterCostBaseline
        EXCEPT
        SELECT m.* FROM pt.master_cost_rate AS m
    )
    OR EXISTS (
        SELECT m.* FROM pt.master_cost_rate AS m
        EXCEPT
        SELECT * FROM #MasterCostBaseline
    )
        THROW 59158, N'master_cost_rate row values changed', 1;

    INSERT INTO @PreservationReport VALUES (
        N'master_cost_and_price_rates',
        N'PASS',
        N'pt.master_cost_rate',
        N'bidirectional EXCEPT *',
        CASE WHEN @HasMasterPrice = 1 THEN N'96 rows; cost and price_per_hour' ELSE N'96 rows; cost_per_hour only' END
    );

    IF @Execute = 0
    BEGIN
        ROLLBACK TRANSACTION;
        SELECT
            N'DRY_RUN_ROLLED_BACK' AS execution_status,
            @ExpectedEligibleCaseCount AS cases_tested,
            @ExpectedDraftResourceDeletes AS resource_rows_tested,
            @ExpectedDraftAdditionalCostDeletes AS additional_cost_rows_tested,
            @ExpectedEligibleCaseCount AS working_drafts_reset,
            @@TRANCOUNT AS open_transactions,
            XACT_STATE() AS xact_state;

        SELECT
            r.preservation_domain,
            CASE r.preservation_domain
                WHEN N'protected_approved_cases' THEN N'Protected Approved cases unchanged'
                WHEN N'pricing_case_all_demo' THEN N'Pricing case records unchanged (15 demos)'
                WHEN N'historical_pricing_versions' THEN N'Historical pricing versions unchanged'
                WHEN N'version_financial_results' THEN N'Version financial results unchanged'
                WHEN N'version_provisional_results' THEN N'Version provisional results unchanged'
                WHEN N'version_cola' THEN N'Version COLA unchanged'
                WHEN N'version_resource_snapshots' THEN N'Version resource snapshots unchanged'
                WHEN N'version_additional_cost_snapshots' THEN N'Version Additional Cost snapshots unchanged'
                WHEN N'approval_requests' THEN N'Approval requests unchanged'
                WHEN N'approval_steps' THEN N'Approval steps unchanged'
                WHEN N'approval_decisions' THEN N'Approval decisions unchanged'
                WHEN N'scenario_headers' THEN N'Scenario headers unchanged'
                WHEN N'scenario_resource_snapshots' THEN N'Scenario resource snapshots unchanged'
                WHEN N'scenario_assumption_snapshots' THEN N'Scenario assumption snapshots (schema note)'
                WHEN N'scenario_financial_results' THEN N'Scenario financial results unchanged'
                WHEN N'scenario_additional_cost_snapshots' THEN N'Scenario Additional Cost snapshots unchanged'
                WHEN N'hr_cost_requests' THEN N'HR records unchanged'
                WHEN N'case_events' THEN N'Case audit events unchanged'
                WHEN N'additional_cost_catalog' THEN N'Additional Cost catalog unchanged'
                WHEN N'master_cost_and_price_rates' THEN N'Master rates unchanged'
                WHEN N'target_working_draft_configuration' THEN N'Target working draft configuration unchanged'
                ELSE r.preservation_domain
            END AS preservation_label,
            r.preservation_status,
            r.table_checked,
            r.comparison_method,
            r.notes
        FROM @PreservationReport AS r
        ORDER BY r.preservation_domain;
    END
    ELSE
    BEGIN
        COMMIT TRANSACTION;
        SELECT
            N'COMMITTED' AS execution_status,
            @ExpectedEligibleCaseCount AS cases_committed,
            @ExpectedDraftResourceDeletes AS resource_rows_deleted,
            @ExpectedDraftAdditionalCostDeletes AS additional_cost_rows_deleted,
            @ExpectedEligibleCaseCount AS working_drafts_reset,
            @@TRANCOUNT AS open_transactions,
            XACT_STATE() AS xact_state;

        SELECT
            r.preservation_domain,
            CASE r.preservation_domain
                WHEN N'protected_approved_cases' THEN N'Protected Approved cases unchanged'
                WHEN N'pricing_case_all_demo' THEN N'Pricing case records unchanged (15 demos)'
                WHEN N'historical_pricing_versions' THEN N'Historical pricing versions unchanged'
                WHEN N'version_financial_results' THEN N'Version financial results unchanged'
                WHEN N'version_provisional_results' THEN N'Version provisional results unchanged'
                WHEN N'version_cola' THEN N'Version COLA unchanged'
                WHEN N'version_resource_snapshots' THEN N'Version resource snapshots unchanged'
                WHEN N'version_additional_cost_snapshots' THEN N'Version Additional Cost snapshots unchanged'
                WHEN N'approval_requests' THEN N'Approval requests unchanged'
                WHEN N'approval_steps' THEN N'Approval steps unchanged'
                WHEN N'approval_decisions' THEN N'Approval decisions unchanged'
                WHEN N'scenario_headers' THEN N'Scenario headers unchanged'
                WHEN N'scenario_resource_snapshots' THEN N'Scenario resource snapshots unchanged'
                WHEN N'scenario_assumption_snapshots' THEN N'Scenario assumption snapshots (schema note)'
                WHEN N'scenario_financial_results' THEN N'Scenario financial results unchanged'
                WHEN N'scenario_additional_cost_snapshots' THEN N'Scenario Additional Cost snapshots unchanged'
                WHEN N'hr_cost_requests' THEN N'HR records unchanged'
                WHEN N'case_events' THEN N'Case audit events unchanged'
                WHEN N'additional_cost_catalog' THEN N'Additional Cost catalog unchanged'
                WHEN N'master_cost_and_price_rates' THEN N'Master rates unchanged'
                WHEN N'target_working_draft_configuration' THEN N'Target working draft configuration unchanged'
                ELSE r.preservation_domain
            END AS preservation_label,
            r.preservation_status,
            r.table_checked,
            r.comparison_method,
            r.notes
        FROM @PreservationReport AS r
        ORDER BY r.preservation_domain;
    END;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;
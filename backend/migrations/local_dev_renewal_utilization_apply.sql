/*
  local_dev_renewal_utilization_apply.sql — PriceTrack_Dev only.

  Initial apply scope: PT5A-2026-0003, 0006, 0009 (Draft + Editable working draft).
  PT5A-2026-0012 and 0015 are excluded (Submitted — SUBMITTED_INTENTIONALLY_EXCLUDED).

  Eligibility rules mirror local_dev_renewal_utilization_preview.sql and _verify.sql.

  @ConfirmApply = 0, @Execute = 0 — eligibility preview only (no transaction).
  @ConfirmApply = 1, @Execute = 0 — transactional dry-run (UPDATE + checks, then ROLLBACK).
  @ConfirmApply = 1, @Execute = 1 — commit when all guards pass.

  @AcknowledgePricingCaseTriggers must be 1 when @ConfirmApply = 1 (after reviewing trigger list).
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

/* --- Five-demo Salesforce + proposal uniqueness (application-normalized classification) --- */
IF EXISTS (
    SELECT pc.proposal_number
    FROM @DemoUtilization AS d
    INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = d.proposal_number
    GROUP BY pc.proposal_number
    HAVING COUNT_BIG(*) <> 1
)
    THROW 59010, N'Duplicate pricing_case rows for a demo proposal_number', 1;

IF EXISTS (
    SELECT 1
    FROM (
        SELECT
            d.proposal_number,
            COUNT_BIG(sf.opp_id_norm) AS sf_row_count
        FROM @DemoUtilization AS d
        INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = d.proposal_number
        INNER JOIN [sandbox_project-track].dbo.salesforce_opportunities AS sf
            ON UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity ID]))), N''))
             = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
        GROUP BY d.proposal_number
        HAVING COUNT_BIG(sf.opp_id_norm) <> 1
    ) AS bad
)
    THROW 59011, N'Each demo proposal must match exactly one Salesforce opportunity row', 1;

IF EXISTS (
    SELECT 1
    FROM @DemoUtilization AS d
    INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = d.proposal_number
    INNER JOIN [sandbox_project-track].dbo.salesforce_opportunities AS sf
        ON UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), sf.[Opportunity ID]))), N''))
         = UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N''))
    WHERE CASE LOWER(LTRIM(RTRIM(sf.[Opportunity Type])))
            WHEN N'renewal' THEN N'Renewal'
            WHEN N'existing renewal' THEN N'Renewal'
            ELSE N'OTHER'
        END <> N'Renewal'
)
    THROW 59012, N'All five demo proposals must classify as Renewal per Salesforce mapping rules', 1;

IF EXISTS (
    SELECT opp_id_norm
    FROM (
        SELECT
            UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), pc.opportunity_id))), N'')) AS opp_id_norm
        FROM @DemoUtilization AS d
        INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = d.proposal_number
    ) AS o
    GROUP BY opp_id_norm
    HAVING COUNT_BIG(*) > 1
)
    THROW 59013, N'Ambiguous Salesforce opportunity match — duplicate opp_id_norm among five demos', 1;

PRINT N'=== Enabled triggers on pt.pricing_case ===';
SELECT
    t.name AS trigger_name,
    t.is_instead_of_trigger,
    t.is_disabled
FROM sys.triggers AS t
WHERE t.parent_id = OBJECT_ID(N'pt.pricing_case', N'U');

IF EXISTS (
    SELECT 1
    FROM sys.triggers AS t
    WHERE t.parent_id = OBJECT_ID(N'pt.pricing_case', N'U')
      AND t.is_disabled = 0
      AND t.is_instead_of_trigger = 1
)
    THROW 59014, N'Active INSTEAD OF trigger on pt.pricing_case — resolve before apply', 1;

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
  AND CASE LOWER(LTRIM(RTRIM(sf.[Opportunity Type])))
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
    PRINT N'Preview only — set @ConfirmApply = 1 and @AcknowledgePricingCaseTriggers = 1 for transactional dry-run or commit.';
    RETURN;
END;

IF @AcknowledgePricingCaseTriggers = 0
    THROW 59015, N'Set @AcknowledgePricingCaseTriggers = 1 after reviewing pt.pricing_case triggers', 1;

IF @EligibleTargetCount <> @ExpectedTargetCount
    THROW 59004, N'Eligible target count does not equal expected initial apply scope (3)', 1;

BEGIN TRY
    BEGIN TRANSACTION;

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
      AND CASE LOWER(LTRIM(RTRIM(sf.[Opportunity Type])))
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

    /* --- Pre-update baselines (protected objects must not change) --- */
    DECLARE @WdBaseline TABLE (
        case_id uniqueidentifier NOT NULL PRIMARY KEY,
        draft_id uniqueidentifier NOT NULL,
        draft_status nvarchar(32) NOT NULL,
        saved_revision nvarchar(128) NULL,
        bench_loading_pct decimal(9, 6) NULL,
        currency_code nvarchar(8) NULL,
        hours_per_month decimal(10, 4) NULL
    );
    INSERT INTO @WdBaseline
    SELECT
        wd.case_id,
        wd.draft_id,
        wd.draft_status,
        wd.saved_revision,
        wd.bench_loading_pct,
        wd.currency_code,
        wd.hours_per_month
    FROM pt.working_draft AS wd WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @LockedTargets AS lt ON lt.case_id = wd.case_id;

    DECLARE @PvBaseline TABLE (
        version_id uniqueidentifier NOT NULL PRIMARY KEY,
        case_id uniqueidentifier NOT NULL,
        version_number int NOT NULL,
        version_status nvarchar(32) NOT NULL,
        captured_at datetime2(3) NULL,
        submitted_at datetime2(3) NULL,
        governance_version_id uniqueidentifier NULL
    );
    INSERT INTO @PvBaseline
    SELECT
        pv.version_id,
        pv.case_id,
        pv.version_number,
        pv.version_status,
        pv.captured_at,
        pv.submitted_at,
        pv.governance_version_id
    FROM pt.pricing_version AS pv WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @LockedTargets AS lt ON lt.case_id = pv.case_id;

    DECLARE @VfrBaseline TABLE (
        version_id uniqueidentifier NOT NULL PRIMARY KEY,
        total_cost decimal(19, 4) NULL,
        total_revenue decimal(19, 4) NULL,
        cm_pct decimal(11, 6) NULL,
        calculated_at datetime2(3) NULL
    );
    INSERT INTO @VfrBaseline
    SELECT
        vfr.version_id,
        vfr.total_cost,
        vfr.total_revenue,
        vfr.cm_pct,
        vfr.calculated_at
    FROM pt.version_financial_result AS vfr WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @PvBaseline AS pb ON pb.version_id = vfr.version_id;

    DECLARE @PsSnapshotBaseline TABLE (
        scenario_id uniqueidentifier NOT NULL PRIMARY KEY,
        case_id uniqueidentifier NOT NULL,
        scenario_kind nvarchar(64) NOT NULL,
        input_fingerprint nvarchar(128) NULL,
        deleted_at datetime2(3) NULL
    );
    INSERT INTO @PsSnapshotBaseline
    SELECT ps.scenario_id, ps.case_id, ps.scenario_kind, ps.input_fingerprint, ps.deleted_at
    FROM pt.pricing_scenario AS ps WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @LockedTargets AS lt ON lt.case_id = ps.case_id;

    DECLARE @SrCountBaseline TABLE (scenario_id uniqueidentifier NOT NULL PRIMARY KEY, result_count bigint NOT NULL);
    INSERT INTO @SrCountBaseline
    SELECT psb.scenario_id, COUNT_BIG(sr.scenario_result_id)
    FROM @PsSnapshotBaseline AS psb
    LEFT JOIN pt.scenario_result AS sr WITH (UPDLOCK, HOLDLOCK) ON sr.scenario_id = psb.scenario_id
    GROUP BY psb.scenario_id;

    DECLARE @ArBaseline TABLE (
        approval_request_id uniqueidentifier NOT NULL PRIMARY KEY,
        version_id uniqueidentifier NOT NULL,
        case_id uniqueidentifier NOT NULL,
        status nvarchar(32) NOT NULL
    );
    INSERT INTO @ArBaseline
    SELECT ar.approval_request_id, ar.version_id, pb.case_id, ar.status
    FROM pt.approval_request AS ar WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @PvBaseline AS pb ON pb.version_id = ar.version_id;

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

  /* --- Post-update baseline comparison --- */
    IF EXISTS (
        SELECT 1
        FROM @WdBaseline AS b
        INNER JOIN pt.working_draft AS wd ON wd.case_id = b.case_id
        WHERE wd.draft_id <> b.draft_id
           OR wd.draft_status <> b.draft_status
           OR ISNULL(wd.saved_revision, N'') <> ISNULL(b.saved_revision, N'')
           OR ISNULL(wd.bench_loading_pct, -1) <> ISNULL(b.bench_loading_pct, -1)
           OR ISNULL(wd.currency_code, N'') <> ISNULL(b.currency_code, N'')
           OR ISNULL(wd.hours_per_month, -1) <> ISNULL(b.hours_per_month, -1)
    )
        THROW 59020, N'Post-update failed: working_draft baseline changed', 1;

    IF EXISTS (
        SELECT pb.version_id
        FROM @PvBaseline AS pb
        FULL OUTER JOIN pt.pricing_version AS pv ON pv.version_id = pb.version_id
        WHERE pb.version_id IS NULL
           OR pv.version_id IS NULL
           OR pv.version_number <> pb.version_number
           OR pv.version_status <> pb.version_status
           OR ISNULL(pv.captured_at, '19000101') <> ISNULL(pb.captured_at, '19000101')
           OR ISNULL(pv.submitted_at, '19000101') <> ISNULL(pb.submitted_at, '19000101')
           OR ISNULL(pv.governance_version_id, '00000000-0000-0000-0000-000000000001')
                <> ISNULL(pb.governance_version_id, '00000000-0000-0000-0000-000000000001')
    )
        THROW 59021, N'Post-update failed: pricing_version baseline changed', 1;

    IF EXISTS (
        SELECT vb.version_id
        FROM @VfrBaseline AS vb
        FULL OUTER JOIN pt.version_financial_result AS vfr ON vfr.version_id = vb.version_id
        WHERE vb.version_id IS NULL
           OR vfr.version_id IS NULL
           OR ISNULL(vfr.total_cost, -1) <> ISNULL(vb.total_cost, -1)
           OR ISNULL(vfr.total_revenue, -1) <> ISNULL(vb.total_revenue, -1)
           OR ISNULL(vfr.cm_pct, -1) <> ISNULL(vb.cm_pct, -1)
           OR ISNULL(vfr.calculated_at, '19000101') <> ISNULL(vb.calculated_at, '19000101')
    )
        THROW 59022, N'Post-update failed: version_financial_result baseline changed', 1;

    IF EXISTS (
        SELECT b.scenario_id
        FROM @PsSnapshotBaseline AS b
        FULL OUTER JOIN pt.pricing_scenario AS ps ON ps.scenario_id = b.scenario_id
        WHERE b.scenario_id IS NULL
           OR ps.scenario_id IS NULL
           OR ps.scenario_kind <> b.scenario_kind
           OR ISNULL(ps.input_fingerprint, N'') <> ISNULL(b.input_fingerprint, N'')
           OR ISNULL(ps.deleted_at, '19000101') <> ISNULL(b.deleted_at, '19000101')
    )
        THROW 59023, N'Post-update failed: pricing_scenario snapshot baseline changed', 1;

    IF EXISTS (
        SELECT b.scenario_id
        FROM @SrCountBaseline AS b
        LEFT JOIN (
            SELECT ps.scenario_id, COUNT_BIG(sr.scenario_result_id) AS result_count
            FROM pt.pricing_scenario AS ps
            LEFT JOIN pt.scenario_result AS sr ON sr.scenario_id = ps.scenario_id
            INNER JOIN @LockedTargets AS lt ON lt.case_id = ps.case_id
            GROUP BY ps.scenario_id
        ) AS cur ON cur.scenario_id = b.scenario_id
        WHERE ISNULL(cur.result_count, -1) <> b.result_count
    )
        THROW 59025, N'Post-update failed: scenario_result row count changed', 1;

    IF EXISTS (
        SELECT b.approval_request_id
        FROM @ArBaseline AS b
        FULL OUTER JOIN pt.approval_request AS ar ON ar.approval_request_id = b.approval_request_id
        WHERE b.approval_request_id IS NULL
           OR ar.approval_request_id IS NULL
           OR ar.status <> b.status
           OR ar.version_id <> b.version_id
    )
        THROW 59024, N'Post-update failed: approval_request baseline changed', 1;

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
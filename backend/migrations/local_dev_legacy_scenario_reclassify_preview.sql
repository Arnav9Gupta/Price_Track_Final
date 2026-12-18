/*
  local_dev_legacy_scenario_reclassify_preview.sql
  READ-ONLY — preview reclassify three pinned legacy Base rows to LegacyBase.
  Prerequisite: CK_scenario_kind permits LegacyBase (see local_dev_scenario_kind_check_*).
  Cursor does not execute this script.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59600, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @ExpectedTargetCount int = 3;
DECLARE @ExpectedLegacySavedCount int = 5;

DECLARE @PinnedTargets TABLE (
    proposal_number nvarchar(64) NOT NULL,
    scenario_name nvarchar(160) NOT NULL,
    scenario_id uniqueidentifier NOT NULL PRIMARY KEY
);

INSERT INTO @PinnedTargets (proposal_number, scenario_name, scenario_id) VALUES
    (N'PT5A-2026-0001', N'Base example 1', N'37D97962-98B4-55B2-BB59-A4B95CD48C01'),
    (N'PT5A-2026-0002', N'Base example 2', N'BE30FC5C-A529-52AE-A7CA-6E2BEFAEE405'),
    (N'PT5A-2026-0003', N'Base example 3', N'550F74BD-00D1-5329-AD75-B9D782A06FFF');

DECLARE @ReqObjects TABLE (obj sysname NOT NULL PRIMARY KEY);
INSERT INTO @ReqObjects (obj) VALUES
    (N'pt.pricing_case'), (N'pt.pricing_scenario'), (N'pt.scenario_result'),
    (N'pt.scenario_resource'), (N'pt.scenario_additional_cost'),
    (N'pt.pricing_version'), (N'pt.version_financial_result'), (N'pt.case_event'),
    (N'dbo.auth_users');

IF EXISTS (SELECT 1 FROM @ReqObjects AS o WHERE OBJECT_ID(o.obj, N'U') IS NULL)
    THROW 59601, N'Schema preflight failed — mandatory table missing.', 1;

SELECT N'ck_scenario_kind' AS section,
       cc.name,
       cc.definition,
       cc.is_disabled,
       cc.is_not_trusted
FROM sys.check_constraints AS cc
WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_scenario')
  AND cc.name = N'CK_scenario_kind';

DECLARE @KindCheck nvarchar(max) = (
    SELECT cc.definition FROM sys.check_constraints AS cc
    WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_scenario') AND cc.name = N'CK_scenario_kind'
);

IF @KindCheck IS NULL OR @KindCheck NOT LIKE N'%LegacyBase%'
BEGIN
    SELECT N'blocker' AS section,
           N'CK_scenario_kind must permit LegacyBase — run local_dev_scenario_kind_check_apply first' AS message;
    THROW 59602, N'CHECK constraint does not yet permit LegacyBase.', 1;
END

SELECT N'base_unique_index' AS section,
       i.name,
       i.is_unique,
       i.is_disabled,
       i.has_filter,
       i.filter_definition,
       STRING_AGG(c.name, N', ') WITHIN GROUP (ORDER BY ic.key_ordinal) AS key_columns
FROM sys.indexes AS i
INNER JOIN sys.index_columns AS ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
INNER JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
WHERE i.object_id = OBJECT_ID(N'pt.pricing_scenario')
  AND i.name = N'UX_pricing_scenario_one_base_per_case'
GROUP BY i.name, i.is_unique, i.is_disabled, i.has_filter, i.filter_definition;

SELECT N'pinned_target_validation' AS section,
       pt.proposal_number,
       pt.scenario_name,
       pt.scenario_id,
       ps.scenario_kind,
       ps.snapshot_contract_version,
       ps.captured_draft_revision,
       ps.deleted_at,
       CASE
           WHEN ps.scenario_id IS NULL THEN N'missing_row'
           WHEN pc.proposal_number IS NULL THEN N'proposal_mismatch'
           WHEN ps.scenario_name <> pt.scenario_name THEN N'name_mismatch'
           WHEN ps.scenario_kind <> N'Base' THEN N'not_base'
           WHEN ps.snapshot_contract_version IS NOT NULL THEN N'unexpected_contract_version'
           WHEN ps.captured_draft_revision IS NOT NULL THEN N'unexpected_revision'
           WHEN ps.deleted_at IS NOT NULL THEN N'deleted'
           ELSE N'eligible'
       END AS eligibility
FROM @PinnedTargets AS pt
LEFT JOIN pt.pricing_scenario AS ps ON ps.scenario_id = pt.scenario_id
LEFT JOIN pt.pricing_case AS pc ON pc.case_id = ps.case_id AND pc.proposal_number = pt.proposal_number
ORDER BY pt.proposal_number;

IF (
    SELECT COUNT(*)
    FROM @PinnedTargets AS pt
    INNER JOIN pt.pricing_scenario AS ps ON ps.scenario_id = pt.scenario_id
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = ps.case_id AND pc.proposal_number = pt.proposal_number
    WHERE ps.scenario_name = pt.scenario_name
      AND ps.scenario_kind = N'Base'
      AND ps.snapshot_contract_version IS NULL
      AND ps.captured_draft_revision IS NULL
      AND ps.deleted_at IS NULL
) <> @ExpectedTargetCount
    THROW 59603, N'GUARD FAILED: Expected exactly 3 eligible pinned Base targets.', 1;

SELECT N'legacy_saved_scenarios' AS section,
       pc.proposal_number,
       ps.scenario_id,
       ps.scenario_name,
       ps.scenario_kind
FROM pt.pricing_case AS pc
INNER JOIN pt.pricing_scenario AS ps ON ps.case_id = pc.case_id AND ps.deleted_at IS NULL
WHERE pc.proposal_number IN (N'PT5A-2026-0001', N'PT5A-2026-0002', N'PT5A-2026-0003', N'PT5A-2026-0011')
  AND ps.scenario_kind = N'Saved'
ORDER BY pc.proposal_number, ps.scenario_name;

IF (
    SELECT COUNT(*)
    FROM pt.pricing_scenario AS ps
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = ps.case_id
    WHERE pc.proposal_number IN (N'PT5A-2026-0001', N'PT5A-2026-0002', N'PT5A-2026-0003', N'PT5A-2026-0011')
      AND ps.scenario_kind = N'Saved'
      AND ps.deleted_at IS NULL
) <> @ExpectedLegacySavedCount
    THROW 59604, N'GUARD FAILED: Expected exactly 5 legacy Saved scenarios.', 1;

DECLARE @Case0001 uniqueidentifier = (
    SELECT pc.case_id
    FROM pt.pricing_case AS pc
    INNER JOIN @PinnedTargets AS pt ON pt.proposal_number = N'PT5A-2026-0001'
    WHERE pc.proposal_number = pt.proposal_number
);

SELECT N'pt5a_official_financial_baseline' AS section,
       pv.version_number,
       pv.version_status,
       vfr.total_revenue,
       vfr.total_cost,
       vfr.cm_pct,
       vfr.total_projected_gm_pct AS actual_overall_gm_pct
FROM pt.pricing_version AS pv
INNER JOIN pt.version_financial_result AS vfr ON vfr.version_id = pv.version_id
WHERE pv.case_id = @Case0001 AND pv.version_number IN (2, 3)
ORDER BY pv.version_number;

SELECT N'expected_official_values_reference' AS section,
       N'V2: rev=1859160.0000 cost=1134604.6000 cm=0.389722 gm=0.318162' AS v2,
       N'V3: rev=3142056.0000 cost=2016892.6000 cm=0.358098 gm=0.292345' AS v3;

SELECT N'preview_summary' AS section,
       @ExpectedTargetCount AS pinned_targets,
       N'Only scenario_kind Base -> LegacyBase on pinned scenario_id values' AS mutation_scope;
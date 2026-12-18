/*
  local_dev_legacy_scenario_reclassify_verify.sql
  READ-ONLY post-repair verification (run after dry-run rollback OR commit).
  Cursor does not execute this script.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59700, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @Confirmed0001 uniqueidentifier = N'37D97962-98B4-55B2-BB59-A4B95CD48C01';
DECLARE @ExpectedLegacyBaseNames TABLE (proposal_number nvarchar(64) NOT NULL, scenario_name nvarchar(160) NOT NULL PRIMARY KEY (proposal_number, scenario_name));
INSERT INTO @ExpectedLegacyBaseNames VALUES
    (N'PT5A-2026-0001', N'Base example 1'),
    (N'PT5A-2026-0002', N'Base example 2'),
    (N'PT5A-2026-0003', N'Base example 3');

SELECT N'legacy_base_rows' AS section,
       pc.proposal_number,
       ps.scenario_id,
       ps.scenario_name,
       ps.scenario_kind,
       ps.snapshot_contract_version,
       ps.captured_draft_revision
FROM @ExpectedLegacyBaseNames AS e
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = e.proposal_number
INNER JOIN pt.pricing_scenario AS ps ON ps.case_id = pc.case_id
    AND ps.scenario_name = e.scenario_name
    AND ps.deleted_at IS NULL
ORDER BY pc.proposal_number;

SELECT N'guard_legacy_base_count' AS section,
       COUNT(*) AS legacy_base_matching_catalog
FROM @ExpectedLegacyBaseNames AS e
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = e.proposal_number
INNER JOIN pt.pricing_scenario AS ps ON ps.case_id = pc.case_id
    AND ps.scenario_name = e.scenario_name
    AND ps.scenario_kind = N'LegacyBase'
    AND ps.deleted_at IS NULL;

SELECT N'guard_pt5a_0001_id' AS section,
       ps.scenario_id,
       CASE WHEN ps.scenario_id = @Confirmed0001 THEN 1 ELSE 0 END AS matches_confirmed_id
FROM pt.pricing_case AS pc
INNER JOIN pt.pricing_scenario AS ps ON ps.case_id = pc.case_id AND ps.scenario_name = N'Base example 1' AND ps.deleted_at IS NULL
WHERE pc.proposal_number = N'PT5A-2026-0001';

SELECT N'remaining_base_on_authorized_proposals' AS section,
       pc.proposal_number,
       ps.scenario_id,
       ps.scenario_name
FROM pt.pricing_case AS pc
INNER JOIN pt.pricing_scenario AS ps ON ps.case_id = pc.case_id
WHERE pc.proposal_number IN (N'PT5A-2026-0001', N'PT5A-2026-0002', N'PT5A-2026-0003')
  AND ps.scenario_kind = N'Base'
  AND ps.deleted_at IS NULL;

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

SELECT N'guard_saved_count' AS section, COUNT(*) AS saved_count
FROM pt.pricing_scenario AS ps
INNER JOIN pt.pricing_case AS pc ON pc.case_id = ps.case_id
WHERE pc.proposal_number IN (N'PT5A-2026-0001', N'PT5A-2026-0002', N'PT5A-2026-0003', N'PT5A-2026-0011')
  AND ps.scenario_kind = N'Saved'
  AND ps.deleted_at IS NULL;

DECLARE @Case0001 uniqueidentifier = (SELECT case_id FROM pt.pricing_case WHERE proposal_number = N'PT5A-2026-0001');

SELECT N'pt5a_official_v2_v3_financials' AS section,
       pv.version_number,
       pv.version_status,
       vfr.total_revenue,
       vfr.total_cost,
       vfr.cm_pct,
       vfr.total_projected_gm_pct
FROM pt.pricing_version AS pv
INNER JOIN pt.version_financial_result AS vfr ON vfr.version_id = pv.version_id
WHERE pv.case_id = @Case0001 AND pv.version_number IN (2, 3)
ORDER BY pv.version_number;

SELECT N'recent_operator_repair_events' AS section,
       ce.occurred_at,
       ce.actor_user_id,
       ce.event_type,
       ce.details_json
FROM pt.case_event AS ce
WHERE ce.case_id IN (
    SELECT case_id FROM pt.pricing_case
    WHERE proposal_number IN (N'PT5A-2026-0001', N'PT5A-2026-0002', N'PT5A-2026-0003')
)
  AND ce.event_type = N'OperatorDataRepair'
  AND ce.details_json LIKE N'%local_dev_legacy_scenario_reclassify_apply%'
ORDER BY ce.occurred_at DESC;

SELECT N'verification_summary' AS section,
       N'Expect 3 LegacyBase on catalog names; 0 Base on 0001-0003; 5 Saved; V2/V3 financials unchanged vs preview baseline' AS expectation;
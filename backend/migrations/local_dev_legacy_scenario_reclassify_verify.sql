/*
  local_dev_legacy_scenario_reclassify_verify.sql
  READ-ONLY post-reclassify verification.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59700, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @PinnedTargets TABLE (
    proposal_number nvarchar(64) NOT NULL,
    scenario_name nvarchar(160) NOT NULL,
    scenario_id uniqueidentifier NOT NULL PRIMARY KEY
);

INSERT INTO @PinnedTargets VALUES
    (N'PT5A-2026-0001', N'Base example 1', N'37D97962-98B4-55B2-BB59-A4B95CD48C01'),
    (N'PT5A-2026-0002', N'Base example 2', N'BE30FC5C-A529-52AE-A7CA-6E2BEFAEE405'),
    (N'PT5A-2026-0003', N'Base example 3', N'550F74BD-00D1-5329-AD75-B9D782A06FFF');

SELECT N'pinned_legacy_base_rows' AS section,
       pt.proposal_number,
       ps.scenario_id,
       ps.scenario_name,
       ps.scenario_kind
FROM @PinnedTargets AS pt
INNER JOIN pt.pricing_scenario AS ps ON ps.scenario_id = pt.scenario_id
ORDER BY pt.proposal_number;

SELECT N'guard_legacy_base_count' AS section,
       COUNT(*) AS legacy_base_on_pins
FROM @PinnedTargets AS pt
INNER JOIN pt.pricing_scenario AS ps ON ps.scenario_id = pt.scenario_id
WHERE ps.scenario_kind = N'LegacyBase' AND ps.deleted_at IS NULL;

SELECT N'remaining_base_on_0001_0003' AS section, pc.proposal_number, ps.scenario_id, ps.scenario_name
FROM pt.pricing_case AS pc
INNER JOIN pt.pricing_scenario AS ps ON ps.case_id = pc.case_id
WHERE pc.proposal_number IN (N'PT5A-2026-0001', N'PT5A-2026-0002', N'PT5A-2026-0003')
  AND ps.scenario_kind = N'Base' AND ps.deleted_at IS NULL;

SELECT N'legacy_saved_count' AS section, COUNT(*) AS saved_count
FROM pt.pricing_scenario AS ps
INNER JOIN pt.pricing_case AS pc ON pc.case_id = ps.case_id
WHERE pc.proposal_number IN (N'PT5A-2026-0001', N'PT5A-2026-0002', N'PT5A-2026-0003', N'PT5A-2026-0011')
  AND ps.scenario_kind = N'Saved' AND ps.deleted_at IS NULL;

DECLARE @Case0001 uniqueidentifier = (SELECT case_id FROM pt.pricing_case WHERE proposal_number = N'PT5A-2026-0001');

SELECT N'pt5a_v2_v3_official_financials' AS section,
       pv.version_number,
       vfr.total_revenue,
       vfr.total_cost,
       vfr.cm_pct,
       vfr.total_projected_gm_pct
FROM pt.pricing_version AS pv
INNER JOIN pt.version_financial_result AS vfr ON vfr.version_id = pv.version_id
WHERE pv.case_id = @Case0001 AND pv.version_number IN (2, 3)
ORDER BY pv.version_number;

SELECT N'operator_repair_audit_events' AS section, ce.occurred_at, ce.event_id, ce.details_json
FROM pt.case_event AS ce
WHERE ce.event_type = N'OperatorDataRepair'
  AND ce.details_json LIKE N'%local_dev_legacy_scenario_reclassify_apply%'
ORDER BY ce.occurred_at DESC;
/*
  local_dev_new_base_scenario_completeness_verify.sql
  READ-ONLY — verify a newly captured Base Scenario (post-reclassify) on a case.
  Parameterize @Proposal or @CaseId before running in SSMS.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59710, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @Proposal nvarchar(64) = N'PT5A-2026-0002'; /* eligible unapproved case for capture testing */

DECLARE @CaseId uniqueidentifier = (SELECT case_id FROM pt.pricing_case WHERE proposal_number = @Proposal);

IF @CaseId IS NULL
    THROW 59711, N'Case not found for @Proposal.', 1;

SELECT N'case_rollout_eligibility_hint' AS section,
       pc.proposal_number,
       pc.case_status,
       pc.created_at AS case_created_at_utc_naive,
       N'Automatic capture requires BASE_CAPTURE_ELIGIBLE_SINCE_UTC and created_at >= boundary' AS note
FROM pt.pricing_case AS pc
WHERE pc.case_id = @CaseId;

SELECT N'base_and_legacy_headers' AS section,
       ps.scenario_id,
       ps.scenario_name,
       ps.scenario_kind,
       ps.snapshot_contract_version,
       ps.captured_draft_revision,
       ps.input_fingerprint,
       ps.created_at
FROM pt.pricing_scenario AS ps
WHERE ps.case_id = @CaseId AND ps.deleted_at IS NULL
  AND ps.scenario_kind IN (N'Base', N'LegacyBase')
ORDER BY ps.scenario_kind, ps.created_at;

SELECT N'guard_at_most_one_base' AS section, COUNT(*) AS current_base_count
FROM pt.pricing_scenario AS ps
WHERE ps.case_id = @CaseId AND ps.scenario_kind = N'Base' AND ps.deleted_at IS NULL;

SELECT N'new_base_completeness' AS section,
       ps.scenario_id,
       CASE WHEN ps.snapshot_contract_version IS NOT NULL THEN 1 ELSE 0 END AS has_contract_version,
       CASE WHEN ps.captured_draft_revision IS NOT NULL AND LEN(ps.captured_draft_revision) = 64 THEN 1 ELSE 0 END AS has_revision,
       sr.total_revenue,
       sr.total_cost,
       sr.cm_pct,
       sr.projected_gm_pct,
       (SELECT COUNT_BIG(*) FROM pt.scenario_resource AS res WHERE res.scenario_id = ps.scenario_id) AS resource_rows,
       (SELECT COUNT_BIG(*) FROM pt.scenario_additional_cost AS sac WHERE sac.scenario_id = ps.scenario_id) AS additional_cost_rows
FROM pt.pricing_scenario AS ps
LEFT JOIN pt.scenario_result AS sr ON sr.scenario_id = ps.scenario_id
WHERE ps.case_id = @CaseId AND ps.scenario_kind = N'Base' AND ps.deleted_at IS NULL;

SELECT N'expected_after_successful_capture' AS section,
       N'Exactly one Base row with snapshot_contract_version set, 64-char captured_draft_revision, populated scenario_result totals' AS message;
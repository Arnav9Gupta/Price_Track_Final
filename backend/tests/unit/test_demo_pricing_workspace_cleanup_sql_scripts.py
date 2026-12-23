"""Contract checks for demo pricing workspace cleanup SSMS scripts (no database I/O)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'migrations'

INSPECT = (ROOT / 'local_dev_demo_pricing_workspace_cleanup_inspection_readonly.sql').read_text(encoding='utf-8')
PREVIEW = (ROOT / 'local_dev_demo_pricing_workspace_cleanup_preview.sql').read_text(encoding='utf-8')
APPLY = (ROOT / 'local_dev_demo_pricing_workspace_cleanup_apply.sql').read_text(encoding='utf-8')
VERIFY = (ROOT / 'local_dev_demo_pricing_workspace_cleanup_verify_readonly.sql').read_text(encoding='utf-8')

CASE_IDS = (
    'E44070B4-C7CD-51A9-BE17-F01816D3C9DA',
    'D6664878-5E84-55B0-9AE3-A640A887A41D',
    '4CC647A8-0FF6-574E-9225-2D9235C1BE11',
)

CLEANUP_PROPOSALS = tuple(f'PT5A-2026-000{x}' for x in range(3, 10)) + tuple(
    f'PT5A-2026-00{x}' for x in (10, 12, 14, 15)
)

PROTECTED_PROPOSALS = (
    'PT5A-2026-0001',
    'PT5A-2026-0002',
    'PT5A-2026-0011',
    'PT5A-2026-0013',
)


def test_explicit_inventory_fifteen_cases_and_case_ids():
    for prop in (*PROTECTED_PROPOSALS, *CLEANUP_PROPOSALS):
        assert prop in INSPECT
    for case_id in CASE_IDS:
        assert case_id in INSPECT
    assert 'expected_case_id' in INSPECT
    assert 'PROTECTED_APPROVED' in INSPECT
    assert 'CLEANUP_DRAFT' in INSPECT
    assert 'CLEANUP_SUBMITTED' in INSPECT
    assert 'PT5A-2026-%' not in INSPECT.replace("N'PT5A-2026-%'", '')


def test_salesforce_source_and_no_server_dmv():
    for text in (INSPECT, PREVIEW, APPLY):
        assert '[sandbox_project-track].dbo.salesforce_opportunities' in text
        assert 'FROM dbo.salesforce_opportunities' not in text
        assert 'JOIN dbo.salesforce_opportunities' not in text
    for text in (INSPECT, PREVIEW, VERIFY, APPLY):
        assert 'sys.dm_tran_active_transactions' not in text
        assert '@@TRANCOUNT' in text
        assert 'XACT_STATE()' in text


def test_inspection_hr_scenario_and_submitted_eligibility():
    assert 'hr_cost_request' in INSPECT
    assert 'scenario_rows_linked_to_target_draft_resource' in INSPECT
    assert 'illustrative_provisional_v1_count' in INSPECT
    assert 'has_approved_pricing_version' in INSPECT
    assert 'DELETE FROM pt.' not in INSPECT


def test_preview_expected_aggregates_and_exclusions():
    assert '@ExpectedEligibleCaseCount int = 11' in PREVIEW
    assert '@ExpectedDraftResourceDeletes bigint = 25' in PREVIEW
    assert '@ExpectedDraftAdditionalCostDeletes bigint = 17' in PREVIEW
    assert 'AGGREGATE_MATCH_OK' in PREVIEW
    assert 'BLOCKED_HR_DEPENDENCY' in PREVIEW
    assert 'BLOCKED_SCENARIO_DRAFT_LINK' in PREVIEW
    assert 'BLOCKED_SUBMITTED_PATTERN' in PREVIEW
    assert 'CLEANUP_ELIGIBLE' in PREVIEW
    assert 'DELETE FROM pt.' not in PREVIEW


def test_apply_group_by_inventory_case_id_projection():
    assert (
        "    SELECT i.expected_case_id\n"
        "    FROM @DemoInventory AS i\n"
        "    GROUP BY i.expected_case_id\n"
    ) in APPLY


def test_apply_no_invalid_draft_child_case_id_columns():
    for text in (INSPECT, PREVIEW, APPLY, VERIFY):
        assert 'dr.case_id' not in text
        assert 'dac.case_id' not in text


def test_apply_rollback_safe_preservation_report():
    declare_idx = APPLY.index('DECLARE @PreservationReport TABLE')
    confirm_idx = APPLY.index('IF @ConfirmApply = 0')
    assert declare_idx < confirm_idx
    assert '#PreservationReport' not in APPLY
    assert 'FROM @PreservationReport' in APPLY
    rollback_idx = APPLY.index('ROLLBACK TRANSACTION')
    report_use_after = APPLY.index('FROM @PreservationReport', rollback_idx)
    assert report_use_after > rollback_idx


def test_apply_transactional_eligibility_revalidation():
    assert 'FULL OUTER JOIN @MutationTargets' in APPLY
    assert '59135' in APPLY
    assert '59136' in APPLY
    assert 'LEFT JOIN pt.draft_resource AS dr ON dr.draft_id = mt.draft_id' in APPLY
    assert 'LEFT JOIN pt.draft_additional_cost AS dac ON dac.draft_id = mt.draft_id' in APPLY
    assert 'COUNT_BIG(dr.draft_resource_id)' in APPLY
    assert 'COUNT_BIG(dac.draft_cost_id)' in APPLY
    assert '59131' in APPLY
    assert '59132' in APPLY


def test_apply_distinct_master_cost_combination_grid():
    distinct_sql = 'SELECT DISTINCT delivery_side, category_snapshot, role_ref, experience_snapshot'
    assert APPLY.count(distinct_sql) >= 2
    assert 'keys_only' in APPLY
    assert 'keys_after' in APPLY
    assert '59124' in APPLY
    assert '59157' in APPLY


def test_apply_protected_resource_baselines_use_working_draft_join():
    assert 'INSERT INTO #DrBaselineProtected' in APPLY
    assert 'INNER JOIN pt.working_draft AS wd ON wd.draft_id = dr.draft_id' in APPLY
    assert 'SELECT * FROM #DrBaselineProtected' in APPLY
    assert 'SELECT dr.*' in APPLY
    assert 'INSERT INTO #DacBaselineProtected' in APPLY
    assert 'SELECT * FROM #DacBaselineProtected' in APPLY
    assert 'SELECT dac.*' in APPLY


def test_apply_defaults_guards_hr_scenario_and_preservation():
    assert '@ConfirmApply bit = 0' in APPLY
    assert '@Execute bit = 0' in APPLY
    assert '@ExpectedEligibleCaseCount int = 11' in APPLY
    assert '@ExpectedDraftResourceDeletes bigint = 25' in APPLY
    assert '@ExpectedDraftAdditionalCostDeletes bigint = 17' in APPLY
    assert 'SET XACT_ABORT ON' in APPLY
    assert 'UPDLOCK, HOLDLOCK' in APPLY
    assert 'DRY_RUN_ROLLED_BACK' in APPLY
    assert 'execution_status' in APPLY
    assert '@PreservationReport' in APPLY
    assert 'protected_approved_cases' in APPLY
    assert 'version_financial_results' in APPLY
    assert 'version_provisional_results' in APPLY
    assert 'approval_steps' in APPLY
    assert 'scenario_financial_results' in APPLY
    assert 'hr_cost_requests' in APPLY
    assert 'additional_cost_catalog' in APPLY
    assert 'target_working_draft_configuration' in APPLY
    assert 'HR cost request references target draft_resource' in APPLY
    assert 'Scenario resource linked to target draft_resource' in APPLY
    assert 'protected draft_resource baseline changed' in APPLY
    assert 'version_financial_result baseline changed' in APPLY
    assert '#VfrBaseline' in APPLY
    assert '#SrfBaseline' in APPLY
    assert '#HrBaseline' in APPLY
    assert '59201' in APPLY
    assert '59124' in APPLY
    assert '59123' in APPLY
    assert 'pricing_case_all_demo' in APPLY
    assert 'preservation_label' in APPLY
    assert 'scenario_assumption_snapshots' in APPLY
    assert 'case_events' in APPLY
    assert '#WdConfigBaselineMutation' in APPLY
    assert 'SKIPPED_NO_TABLE' in APPLY
    assert 'version_cola' in APPLY
    assert 'EXCEPT' in APPLY
    assert 'ROLLBACK TRANSACTION' in APPLY
    assert 'TRUNCATE' not in APPLY
    assert 'DISABLE TRIGGER' not in APPLY.upper()


def test_apply_does_not_touch_forbidden_tables():
    assert 'DELETE FROM pt.pricing_version' not in APPLY
    assert 'DELETE FROM pt.version_resource' not in APPLY
    assert 'DELETE FROM pt.approval_request' not in APPLY
    assert 'DELETE FROM pt.pricing_scenario' not in APPLY
    assert 'UPDATE pt.pricing_case SET case_status' not in APPLY


def test_verify_post_cleanup_states():
    assert 'PASS_EMPTY_WORKSPACE' in VERIFY
    assert 'PASS_PROTECTED_UNCHANGED' in VERIFY
    assert 'CLEANUP_NOT_YET_APPLIED' in VERIFY
    assert 'UNEXPECTED_MISMATCH' in VERIFY
    assert 'master_cost_validity' in VERIFY
    for prop in PROTECTED_PROPOSALS:
        assert prop in VERIFY
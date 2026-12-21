"""Contract checks for renewal utilization SSMS scripts (no database I/O)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'migrations'

PREVIEW = (ROOT / 'local_dev_renewal_utilization_preview.sql').read_text(encoding='utf-8')
APPLY = (ROOT / 'local_dev_renewal_utilization_apply.sql').read_text(encoding='utf-8')
VERIFY = (ROOT / 'local_dev_renewal_utilization_verify.sql').read_text(encoding='utf-8')


def _shared_eligibility_markers(text: str) -> None:
    assert "case_status = N'Draft'" in text
    assert "draft_status = N'Editable'" in text
    assert "WHEN N'renewal' THEN N'Renewal'" in text
    assert "WHEN N'existing renewal' THEN N'Renewal'" in text
    assert 'version_status IN (N\'Submitted\', N\'Approved\')' in text


def test_utilization_preview_covers_five_proposals():
    for prop in ('PT5A-2026-0003', 'PT5A-2026-0006', 'PT5A-2026-0009', 'PT5A-2026-0012', 'PT5A-2026-0015'):
        assert prop in PREVIEW


def test_preview_reports_triggers_and_shared_eligibility():
    assert 'sys.triggers' in PREVIEW
    assert 'INITIAL_APPLY_ELIGIBLE' in PREVIEW
    assert 'SUBMITTED_INTENTIONALLY_EXCLUDED' in PREVIEW
    assert 'PROTECTED_VERSION_SUBMITTED_OR_APPROVED' in PREVIEW
    assert 'salesforce_match_rows' in PREVIEW
    _shared_eligibility_markers(PREVIEW)


def test_initial_apply_scope_is_three_draft_cases():
    assert '@InitialApplyScope' in APPLY
    assert "N'PT5A-2026-0003'" in APPLY
    assert "N'PT5A-2026-0006'" in APPLY
    assert "N'PT5A-2026-0009'" in APPLY
    assert '@ExpectedTargetCount int = 3' in APPLY
    assert 'PT5A-2026-0012' in PREVIEW
    assert '@SubmittedExclusions' in APPLY


def test_apply_guards_and_transactional_dry_run():
    assert '@ConfirmApply bit = 0' in APPLY
    assert '@Execute bit = 0' in APPLY
    assert '@AcknowledgePricingCaseTriggers bit = 0' in APPLY
    assert 'SET XACT_ABORT ON' in APPLY
    assert 'BEGIN TRY' in APPLY
    assert '@@TRANCOUNT > 0' in APPLY
    assert 'UPDLOCK, HOLDLOCK' in APPLY
    assert 'ROLLBACK TRANSACTION' in APPLY
    assert 'contract_end_date changed' in APPLY
    assert 'LIKE N' not in APPLY
    assert '59011' in APPLY
    assert 'is_ms_shipped = 0' in APPLY


def test_apply_salesforce_preflight_uses_opportunity_id_not_sf_column_alias():
    assert 'sf.opp_id_norm' not in APPLY
    assert 'COUNT_BIG(sf.[Opportunity ID])' in APPLY
    assert 'LEFT JOIN pt.pricing_case' in APPLY
    assert 'LEFT JOIN [sandbox_project-track].dbo.salesforce_opportunities' in APPLY
    assert 'salesforce_match_rows' in APPLY


def test_apply_baseline_comparisons_are_scoped_to_locked_targets():
    assert 'FULL OUTER JOIN pt.pricing_version' not in APPLY
    assert 'FULL OUTER JOIN pt.version_financial_result' not in APPLY
    assert 'FULL OUTER JOIN pt.pricing_scenario' not in APPLY
    assert 'FULL OUTER JOIN pt.approval_request' not in APPLY
    assert 'INNER JOIN @LockedTargets AS lt ON lt.case_id = pv.case_id' in APPLY
    assert 'scenario_result financial baseline changed in target scope' in APPLY
    assert 'FROM @SrBaseline' in APPLY
    assert 'sr.total_cost' in APPLY
    assert 'EXCEPT' in APPLY
    assert 'approval_step baseline changed in target scope' in APPLY
    assert 'approval_decision baseline changed in target scope' in APPLY
    assert 'draft_resource baseline changed in target scope' in APPLY
    assert 'scenario_additional_cost baseline changed in target scope' in APPLY


def test_apply_eligibility_transaction_recheck_and_exact_values():
    _shared_eligibility_markers(APPLY)
    assert 'Post-update utilization values do not equal intended demo values' in APPLY
    assert 'pc.prior_sow_weekly_hours <> lt.prior_sow_weekly_hours' in APPLY
    assert 'ar.status = N\'Pending\'' in APPLY


def test_apply_only_updates_utilization_columns_on_pricing_case():
    assert 'UPDATE pc' in APPLY
    assert 'prior_sow_weekly_hours' in APPLY
    assert 'actual_weekly_hours' in APPLY
    update_section = APPLY.split('UPDATE pc', 1)[1].split('DECLARE @RowsUpdated', 1)[0]
    assert 'contract_end_date' not in update_section
    assert 'UPDATE pt.working_draft' not in APPLY
    assert 'UPDATE pt.pricing_version' not in APPLY
    assert 'UPDATE pt.approval_request' not in APPLY


def test_verify_is_read_only_and_reports_states():
    assert 'UPDATE ' not in VERIFY.upper()
    assert 'SUCCESSFULLY_POPULATED' in VERIFY
    assert 'PARTIALLY_POPULATED_REVIEW_REQUIRED' in VERIFY
    assert 'SUBMITTED_INTENTIONALLY_EXCLUDED' in VERIFY
    assert '@@TRANCOUNT' in VERIFY
    assert 'salesforce_match_rows' in VERIFY
    _shared_eligibility_markers(VERIFY)
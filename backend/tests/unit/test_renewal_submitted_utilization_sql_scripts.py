"""Contract checks for submitted-scope renewal utilization SSMS scripts (no database I/O)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'migrations'

PREVIEW = (ROOT / 'local_dev_renewal_submitted_utilization_preview.sql').read_text(encoding='utf-8')
APPLY = (ROOT / 'local_dev_renewal_submitted_utilization_apply.sql').read_text(encoding='utf-8')
VERIFY = (ROOT / 'local_dev_renewal_submitted_utilization_verify.sql').read_text(encoding='utf-8')
ORIGINAL_APPLY = (ROOT / 'local_dev_renewal_utilization_apply.sql').read_text(encoding='utf-8')


def test_submitted_preview_targets_two_proposals_only():
    assert "N'PT5A-2026-0012'" in PREVIEW
    assert "N'PT5A-2026-0015'" in PREVIEW
    assert 'SUBMITTED_APPLY_ELIGIBLE' in PREVIEW
    assert 'PRESERVED_POPULATED_OK' in PREVIEW
    assert 'CASE_STATUS_NOT_SUBMITTED' in PREVIEW
    assert 'ILLUSTRATIVE_APPROVAL_MISMATCH' in PREVIEW


def test_submitted_apply_scope_and_preservation():
    assert '@SubmittedApplyScope' in APPLY
    assert '@PreservedPopulated' in APPLY
    assert '@ExpectedTargetCount int = 2' in APPLY
    assert "case_status = N'Submitted'" in APPLY
    assert "ar.status = N'Illustrative'" in APPLY
    assert "CHARINDEX(N'PROVISIONAL'" in APPLY
    assert 'wd.saved_at IS NULL' in APPLY
    assert 'wd.saved_revision IS NULL' in APPLY
    assert '59214' in APPLY
    insert_targets = APPLY.split('INSERT INTO @Targets', 1)[1].split('DECLARE @EligibleTargetCount', 1)[0]
    assert '@SubmittedApplyScope' in insert_targets
    assert '@InitialApplyScope' not in insert_targets
    assert "N'PT5A-2026-0003'" not in insert_targets


def test_submitted_apply_does_not_touch_original_draft_script():
    assert 'local_dev_renewal_utilization_apply.sql' not in APPLY
    assert ORIGINAL_APPLY.count("case_status = N'Draft'") >= 2
    assert APPLY.count("case_status = N'Submitted'") >= 2


def test_submitted_apply_transaction_guards_and_dry_run():
    assert '@ConfirmApply bit = 0' in APPLY
    assert '@Execute bit = 0' in APPLY
    assert '@AcknowledgePricingCaseTriggers bit = 0' in APPLY
    assert 'SET XACT_ABORT ON' in APPLY
    assert "N'DRY_RUN_ROLLED_BACK'" in APPLY
    assert 'rows_tested' in APPLY
    assert 'ROLLBACK TRANSACTION' in APPLY
    assert 'SYNTHETIC utilization apply committed' in APPLY


def test_submitted_apply_historical_immutability_baselines():
    assert 'pricing_version baseline changed in target scope' in APPLY
    assert 'version_financial_result baseline changed in target scope' in APPLY
    assert 'approval_request baseline changed in target scope' in APPLY
    assert 'UPDATE pt.pricing_version' not in APPLY
    update_section = APPLY.split('UPDATE pc', 1)[1].split('DECLARE @RowsUpdated', 1)[0]
    assert 'contract_end_date' not in update_section


def test_submitted_verify_states_and_preserved_rows():
    assert 'SYNTHETIC_DEV_POPULATED' in VERIFY
    assert 'PRESERVED_DRAFT_SCOPE_POPULATED' in VERIFY
    assert 'j.proposal_number' in VERIFY
    assert 'UPDATE ' not in VERIFY.upper()
    assert 'j.prior_sow_weekly_hours IS NULL' in VERIFY
    assert 'j.actual_weekly_hours IS NULL' in VERIFY


def test_submitted_exact_demo_values():
    assert '(N\'PT5A-2026-0012\', 320, 400)' in APPLY
    assert '(N\'PT5A-2026-0015\', 200, 160)' in APPLY


def test_submitted_scripts_sql_server_null_predicates():
    for text in (PREVIEW, APPLY, VERIFY):
        assert 'IS NULL) <>' not in text
        assert 'IS NULL) !=' not in text
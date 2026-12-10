"""Source-text contract tests for step6g P3 abandon migration (not SQL Server integration)."""
import re
from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parents[2] / 'migrations'
ORIGINAL_P2 = (MIGRATIONS / 'step6g_p2_provisional_versions.sql').read_text(encoding='utf-8')
P3_APPLY = (MIGRATIONS / 'step6g_p3_abandon_unsubmitted_provisional_apply.sql').read_text(encoding='utf-8')
P3_PREVIEW = (MIGRATIONS / 'step6g_p3_abandon_unsubmitted_provisional_preview.sql').read_text(encoding='utf-8')


def test_p2_original_trigger_rejects_all_delete_and_update():
    assert "IF EXISTS (SELECT 1 FROM deleted)" in ORIGINAL_P2
    assert "THROW 51011, ''Finalized provisional result is immutable''" in ORIGINAL_P2
    assert 'P3_CONTRACT_V2' not in ORIGINAL_P2


def test_p3_no_invalid_try_convert_syntax():
    invalid = re.findall(r'TRY_CONVERT\(decimal\(\d+,\s*\d+,\s*@', P3_APPLY)
    assert invalid == []
    assert 'TRY_CONVERT(decimal(38, 10),' in P3_APPLY


def test_p3_session_context_fail_closed():
    assert 'fn_pt_abandon_session_authorized' in P3_APPLY
    assert 'CAST(SESSION_CONTEXT(N''pt_allow_provisional_abandon'') AS int) <> 1' not in P3_APPLY
    assert 'fn_pt_abandon_session_authorized() <> 1' in P3_APPLY


def test_p3_contract_marker_inside_trigger_definitions():
    guard_start = P3_APPLY.index('CREATE OR ALTER TRIGGER pt.TR_version_provisional_result_guard')
    guard_end = P3_APPLY.index('CREATE OR ALTER TRIGGER pt.TR_pricing_version_delete_guard')
    guard_body = P3_APPLY[guard_start:guard_end]
    assert 'P3_CONTRACT_V2' in guard_body
    assert 'P3_CONTRACT_V2' in guard_body
    assert 'DELETE-only' in guard_body


def test_p3_contract_function_requires_sp_and_enabled_triggers():
    assert 'sp_abandon_unsubmitted_provisional_capture' in P3_APPLY
    assert 'is_disabled = 1' in P3_APPLY
    assert 'TR_pricing_version_delete_guard' in P3_APPLY


def test_p3_incomplete_allows_zero_decimal_revenue_cost():
    fn_body = P3_APPLY.split('fn_provisional_snapshot_incomplete')[1].split('fn_p3_abandon_contract_active')[0]
    assert '<= 0' not in fn_body
    assert 'ambiguous' in fn_body.lower() or 'fail closed' in fn_body.lower()
    assert 'preview_available' in fn_body


def test_p3_sp_requires_caller_transaction():
    assert '59208' in P3_APPLY
    assert 'XACT_STATE()' in P3_APPLY
    assert '@@TRANCOUNT = 0' in P3_APPLY


def test_p3_allow_disposable_integration_target():
    assert '@AllowDisposableIntegrationTarget' in P3_APPLY
    assert 'PriceTrack_P3_Integration_Test' in P3_APPLY


def test_p3_sp_checks_case_event_and_supersedes():
    assert '59209' in P3_APPLY
    assert 'case_event' in P3_APPLY
    assert 'supersedes_version_id' in P3_APPLY


def test_p3_preview_is_read_only_inspection():
    assert 'PriceTrack_Dev' in P3_PREVIEW
    assert '@CONFIRM_APPLY' not in P3_PREVIEW


def test_p3_preview_covers_opportunities_01_and_02():
    assert 'PT5A-2026-0001' in P3_PREVIEW
    assert 'PT5A-2026-0002' in P3_PREVIEW
    assert 'manual_review_incomplete_fn_missing' in P3_PREVIEW
    assert 'p3_abandon_eligible_incomplete' in P3_PREVIEW


def test_p3_preview_never_auto_eligible_when_fn_missing():
    assert 'manual_review_incomplete_fn_missing' in P3_PREVIEW
    assert 'inc.fn_available = 0' in P3_PREVIEW
    assert 'p3_abandon_eligible_incomplete' in P3_PREVIEW
    eligible_pos = P3_PREVIEW.index('p3_abandon_eligible_incomplete')
    fn_missing_pos = P3_PREVIEW.index('manual_review_incomplete_fn_missing')
    assert fn_missing_pos < eligible_pos


def test_p3_preview_uses_dynamic_sql_for_contract_fn():
    assert 'sp_executesql' in P3_PREVIEW
    assert 'fn_p3_abandon_contract_active' in P3_PREVIEW


def test_p3_apply_database_guard_has_begin_end():
    assert '/* allowed */' not in P3_APPLY
    assert 'IF NOT (' in P3_APPLY
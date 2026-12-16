"""Contract checks for local_dev SSMS repair scripts (no database I/O)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'migrations'

SALES_PREVIEW = (ROOT / 'local_dev_demo_sales_assignment_repair_preview.sql').read_text(encoding='utf-8')
SALES_APPLY = (ROOT / 'local_dev_demo_sales_assignment_repair_apply.sql').read_text(encoding='utf-8')
PT5A_PREVIEW = (ROOT / 'local_dev_pt5a_pending_approval_repair_preview.sql').read_text(encoding='utf-8')
PT5A_APPLY = (ROOT / 'local_dev_pt5a_pending_approval_repair_apply.sql').read_text(encoding='utf-8')


def test_sales_scripts_do_not_reference_fictitious_audit_table():
    assert 'dbo.pt_assignment_audit' not in SALES_APPLY


def test_apply_scripts_require_repair_operator_not_sales_lead():
    assert '@RepairOperatorUserId uniqueidentifier = NULL' in SALES_APPLY
    assert '@RepairOperatorUserId uniqueidentifier = NULL' in PT5A_APPLY
    assert 'DECLARE @AuditActorUserId' not in SALES_APPLY
    assert 'DECLARE @AuditActorUserId' not in PT5A_APPLY


def test_pt5a_throw_59566_includes_state_and_route_snapshot_not_replaced():
    assert "THROW 59566, N'case_status not Draft and not aligned to @ProposedCaseStatus - resolve manually before apply.', 1" in PT5A_APPLY
    assert 'REPLACE(' not in PT5A_APPLY
    assert 'route_snapshot' in PT5A_PREVIEW


def test_pt5a_scripts_use_deployed_notification_columns():
    for blob in (PT5A_PREVIEW, PT5A_APPLY):
        assert 'notification_recipient_id' in blob
        assert 'notification_event_id' in blob
        assert 'recipient_user_id' in blob
        assert 'dedupe_key' in blob
        assert 'approval_request_id' not in blob.split('pt.notification_event')[1][:500]
        assert 'ne.channel' not in blob
        assert 'recipient_id' not in blob or 'notification_recipient_id' in blob


def test_pt5a_financial_preview_uses_total_projected_gm_pct():
    assert 'total_projected_gm_pct' in PT5A_PREVIEW
    assert 'actual_overall_gm_pct' not in PT5A_PREVIEW.split('version_financial_v2')[1].split('approval_request')[0]


def test_pt5a_wrong_notification_compares_recipient_record_id():
    assert 'A1114ABA-4A23-4677-BCC4-4088FF7BFDEE' in PT5A_PREVIEW
    assert '@WrongRecipientRecordId' in PT5A_APPLY
    assert 'EDBFD5D2-6BA4-4E23-B850-FA85A5707CDA' in PT5A_APPLY


def test_sales_assignment_requires_fifteen_stale_rows():
    assert '@ExpectedStaleCount int = 15' in SALES_PREVIEW
    assert '@ExpectedStaleCount int = 15' in SALES_APPLY
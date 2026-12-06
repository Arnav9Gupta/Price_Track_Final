"""Read-only blocked Provisional V1 recovery assessment."""
from unittest.mock import MagicMock
from uuid import uuid4

from price_track.services.provisional_recovery import assess_provisional_recovery


def test_recovery_advises_save_draft_after_assumption_alignment():
    case_id = uuid4()
    draft_id = uuid4()
    revision = 'a' * 64
    session = MagicMock()
    session.execute.return_value.mappings.return_value.first.return_value = {
        'version_id': str(uuid4()),
        'version_number': 1,
        'version_status': 'Provisional',
        'captured_draft_revision': revision,
        'preview_json': '{"status":"blocked","provisional_total_revenue":null}',
        'financial_status': 'Blocked',
    }
    session.scalar.return_value = None
    out = assess_provisional_recovery(
        session,
        case_id=case_id,
        draft_id=draft_id,
        current_saved_revision=revision,
    )
    assert out['orphan_incomplete_provisional'] is True
    assert out['revision_matches_capture'] is True
    assert any('Save Draft' in step for step in out['recovery_path'])
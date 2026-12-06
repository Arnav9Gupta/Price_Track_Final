"""Mocked unit tests for version_abandon (not SQL Server integration)."""
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from price_track.services import version_abandon as va


def _mapping_first(row):
    result = MagicMock()
    result.mappings.return_value.first.return_value = row
    return result


def test_abandon_contract_checks_object_id_before_fn():
    session = MagicMock()
    session.scalar.side_effect = [0]
    assert va.abandon_provisional_contract(session) is False
    assert 'OBJECT_ID' in str(session.scalar.call_args_list[0][0][0])


def test_abandon_contract_calls_fn_when_present():
    session = MagicMock()
    session.scalar.side_effect = [1, 1]
    assert va.abandon_provisional_contract(session) is True


def test_incomplete_fn_not_called_when_object_missing():
    session = MagicMock()
    session.scalar.side_effect = [0]
    assert va._scalar_incomplete_from_db(session, '{}', '[]') is None


def test_incomplete_fn_invoked_when_present():
    session = MagicMock()
    session.scalar.side_effect = [1, 1]
    assert va._scalar_incomplete_from_db(session, '{"x":1}', '[]') is True


def test_abandon_requires_case_and_draft_scope():
    session = MagicMock()
    session.scalar.side_effect = [1, 1, 1]
    session.execute.return_value = _mapping_first(None)
    with pytest.raises(ValueError, match='scope'):
        va.abandon_unsubmitted_provisional(
            session,
            case_id=uuid4(),
            draft_id=uuid4(),
            version_id=str(uuid4()),
        )


def test_abandon_rejects_complete_snapshot(monkeypatch):
    case_id = uuid4()
    draft_id = uuid4()
    version_id = str(uuid4())
    session = MagicMock()
    row = {
        'version_id': version_id,
        'version_number': 1,
        'captured_draft_revision': 'x',
        'financial_status': 'Blocked',
        'blockers_json': '[]',
        'preview_json': '{"provisional_total_revenue":"0","provisional_total_cost":"0"}',
        'case_id': str(case_id),
        'source_draft_id': str(draft_id),
    }
    session.scalar.side_effect = [1, 1, 1]
    session.execute.side_effect = [MagicMock(), _mapping_first(row)]
    monkeypatch.setattr(va, 'provisional_capture_incomplete', lambda *a, **k: False)
    monkeypatch.setattr(va, '_notification_dependency', lambda *a, **k: False)
    with pytest.raises(ValueError, match='Complete provisional'):
        va.abandon_unsubmitted_provisional(
            session,
            case_id=case_id,
            draft_id=draft_id,
            version_id=version_id,
        )


def test_abandon_executes_stored_procedure(monkeypatch):
    case_id = uuid4()
    draft_id = uuid4()
    version_id = str(uuid4())
    session = MagicMock()
    row = {
        'version_id': version_id,
        'version_number': 1,
        'captured_draft_revision': 'rev',
        'financial_status': 'Blocked',
        'blockers_json': '["x"]',
        'preview_json': '{}',
        'case_id': str(case_id),
        'source_draft_id': str(draft_id),
    }
    session.scalar.side_effect = [1, 1, 1]
    session.execute.side_effect = [MagicMock(), _mapping_first(row), MagicMock()]
    monkeypatch.setattr(va, 'provisional_capture_incomplete', lambda *a, **k: True)
    monkeypatch.setattr(va, '_notification_dependency', lambda *a, **k: False)
    audit = va.abandon_unsubmitted_provisional(
        session,
        case_id=case_id,
        draft_id=draft_id,
        version_id=version_id,
    )
    assert audit['version_number'] == 1
    proc_call = str(session.execute.call_args_list[-1][0][0])
    assert 'sp_abandon_unsubmitted_provisional_capture' in proc_call


def test_abandon_invalidates_connection_on_procedure_failure(monkeypatch):
    case_id = uuid4()
    draft_id = uuid4()
    version_id = str(uuid4())
    session = MagicMock()
    row = {
        'version_id': version_id,
        'version_number': 1,
        'captured_draft_revision': 'rev',
        'financial_status': 'Blocked',
        'blockers_json': '[]',
        'preview_json': None,
        'case_id': str(case_id),
        'source_draft_id': str(draft_id),
    }
    invalidated = {'called': False}

    def fake_invalidate(sess):
        invalidated['called'] = True

    session.scalar.side_effect = [1, 1, 1]

    def execute_side_effect(statement, *args, **kwargs):
        sql = str(statement)
        if 'WITH (UPDLOCK' in sql and 'version_id = :v' in sql:
            return _mapping_first(row)
        if 'sp_abandon_unsubmitted_provisional_capture' in sql:
            raise RuntimeError('delete failed')
        return MagicMock()

    session.execute.side_effect = execute_side_effect
    monkeypatch.setattr(va, 'provisional_capture_incomplete', lambda *a, **k: True)
    monkeypatch.setattr(va, '_notification_dependency', lambda *a, **k: False)
    monkeypatch.setattr(va, '_invalidate_session_connection', fake_invalidate)
    with pytest.raises(RuntimeError, match='delete failed'):
        va.abandon_unsubmitted_provisional(
            session,
            case_id=case_id,
            draft_id=draft_id,
            version_id=version_id,
        )
    assert invalidated['called'] is True


def test_provisional_capture_incomplete_zero_is_complete(monkeypatch):
    session = MagicMock()
    monkeypatch.setattr(va, '_scalar_incomplete_from_db', lambda *a, **k: None)
    preview = '{"provisional_total_revenue": "0", "provisional_total_cost": "0"}'
    session.scalar.side_effect = [preview, '[]']
    assert va.provisional_capture_incomplete(session, str(uuid4())) is False
"""HTTP 503 classification and development diagnostics for approval routes."""
from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy.exc import ProgrammingError
from price_track.diagnostics.approval_sql import (
    approval_sql_phase,
    development_503_detail,
    sqlalchemy_error_details,
)
from fastapi.testclient import TestClient

from price_track.api.v1.approvals import service as approval_service_dep
from price_track.main import create_app
from price_track.repositories.scenarios import ScenarioRepository
from price_track.security.dependencies import Principal, authenticated_principal
from tests.unit.test_app_startup import _mock_databases


def test_development_503_detail_includes_phase_and_native_error():
    exc = ProgrammingError('SELECT 1', {}, Exception('(207) Invalid column name'))
    detail = development_503_detail(exc, operation='submit_preview')
    assert detail['message'] == 'Approval database unavailable'
    assert detail['operation'] == 'submit_preview'
    assert detail['sql_error']['exc_type'] == 'ProgrammingError'


def test_sqlalchemy_error_details_extracts_native_error_from_message():
    exc = ProgrammingError('stmt', {}, Exception('[42S22] [SQL Server]Invalid column (207)'))
    parsed = sqlalchemy_error_details(exc)
    assert parsed.get('native_error') == 207


def test_current_state_readonly_omits_updlock():
    class FakeResult:
        def mappings(self):
            return self

        def one(self):
            return {
                'draft_id': 'd',
                'case_id': 'c',
                'draft_status': 'Editable',
                'vertical': 'x',
                'currency_code': 'USD',
                'hours_per_month': 160,
                'bench_loading_pct': 0,
                'discount_pct': 0,
                'calculation_revision': 'r',
                'applied_scenario_id': None,
                'saved_at': None,
                'saved_by': None,
                'saved_revision': None,
            }

        def __iter__(self):
            return iter([])

    class FakeSession:
        def __init__(self, bucket: list[str]):
            self._bucket = bucket

        def execute(self, sql, params=None):
            self._bucket.append(str(sql))
            return FakeResult()

    read_sql: list[str] = []
    write_sql: list[str] = []
    ScenarioRepository(FakeSession(read_sql)).current_state('draft-id', for_update=False)
    assert 'UPDLOCK' not in ' '.join(read_sql).upper()
    ScenarioRepository(FakeSession(write_sql)).current_state('draft-id', for_update=True)
    assert 'UPDLOCK' in ' '.join(write_sql).upper()


def test_submit_preview_chain_importable():
    from price_track.diagnostics.submit_preview_chain import run_submit_preview_chain_diagnostics

    assert callable(run_submit_preview_chain_diagnostics)


def test_app_factory_imports(settings):
    app = create_app(settings=settings, databases=_mock_databases())
    assert app.title == 'Price Track API'


def test_submit_preview_sqlalchemy_returns_structured_detail_in_development(settings):
    dev_settings = settings.model_copy(update={'app_env': 'development'})
    mock = SimpleNamespace()

    def submit_preview(_case_id):
        raise ProgrammingError('SELECT', {}, Exception('(207) bad column'))

    mock.submit_preview = submit_preview
    app = create_app(settings=dev_settings, databases=_mock_databases())
    principal = Principal(uuid4(), frozenset(), email='test@example.invalid')
    app.dependency_overrides[authenticated_principal] = lambda: principal
    app.dependency_overrides[approval_service_dep] = lambda: mock
    case_id = uuid4()
    with TestClient(app, base_url='http://localhost') as client:
        resp = client.get(f'/pricing-cases/{case_id}/approvals/submit-preview')
    assert resp.status_code == 503
    detail = resp.json()['detail']
    assert isinstance(detail, dict)
    assert detail['message'] == 'Approval database unavailable'
    assert detail['operation'] == 'submit_preview'


def test_approval_sql_phase_sets_context():
    import logging

    log = logging.getLogger('test')
    phase_seen: list[str | None] = []

    def boom():
        from price_track.diagnostics.approval_sql import current_approval_sql_phase

        phase_seen.append(current_approval_sql_phase())
        raise ProgrammingError('x', {}, Exception('fail'))

    with pytest.raises(ProgrammingError):
        with approval_sql_phase(log, 'unit_test_phase', 'case', None):
            boom()
    assert phase_seen == ['unit_test_phase']
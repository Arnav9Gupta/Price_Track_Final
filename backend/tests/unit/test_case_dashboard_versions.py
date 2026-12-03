"""Regression: case_dashboard batch SQL (latest version + approved quote)."""
from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from price_track.repositories.case_dashboard import CaseDashboardRepository
from price_track.services.case_dashboard import CaseDashboardService


class _MappingsResult:
    def __init__(self, rows: list[dict]):
        self._rows = rows

    def mappings(self):
        return iter(self._rows)


class CaptureSQLSession:
    """Records SQL text and returns scripted row sets keyed by query kind."""

    def __init__(self, scripted: dict[str, list[dict]] | None = None):
        self.executed: list[str] = []
        self.scripted = scripted or {}

    def execute(self, query, params):
        sql = query.text if hasattr(query, 'text') else str(query)
        self.executed.append(sql)
        if 'FROM pt.pricing_case AS pc' in sql and 'latest.mx = pv.version_number' in sql:
            return _MappingsResult(self.scripted.get('approved_quotes', []))
        if 'FROM pt.pricing_version AS pv' in sql and ') AS t' in sql:
            return _MappingsResult(self.scripted.get('latest_versions', []))
        if 'pt.case_assignment' in sql:
            return _MappingsResult(self.scripted.get('assignments', []))
        if 'pt.working_draft' in sql:
            return _MappingsResult(self.scripted.get('drafts', []))
        return _MappingsResult([])


def test_list_latest_versions_sql_join_uses_pv_version_number():
    session = CaptureSQLSession()
    repo = CaseDashboardRepository(session)
    case_id = uuid4()
    repo.list_latest_versions([case_id])
    assert len(session.executed) == 1
    sql = session.executed[0]
    assert 'pv.version_number = t.mx' in sql
    assert 't.version_number = t.mx' not in sql
    assert f':c0' in sql or 'case_id IN' in sql


def test_list_latest_versions_empty_case_ids_skips_query():
    session = CaptureSQLSession()
    repo = CaseDashboardRepository(session)
    assert repo.list_latest_versions([]) == {}
    assert session.executed == []


def test_list_latest_versions_returns_row_per_case_with_multiple_versions():
    c1, c2 = uuid4(), uuid4()
    scripted = {
        'latest_versions': [
            {'case_id': c1, 'version_number': 2, 'version_status': 'Approved'},
            {'case_id': c2, 'version_number': 1, 'version_status': 'Draft'},
        ],
    }
    session = CaptureSQLSession(scripted)
    repo = CaseDashboardRepository(session)
    out = repo.list_latest_versions([c1, c2])
    assert out[str(c1).lower()]['version_number'] == 2
    assert out[str(c2).lower()]['version_status'] == 'Draft'


def test_list_latest_versions_no_captured_versions():
    session = CaptureSQLSession({'latest_versions': []})
    repo = CaseDashboardRepository(session)
    assert repo.list_latest_versions([uuid4()]) == {}


def test_list_approved_quote_sql_join_and_latest_approved_only():
    session = CaptureSQLSession()
    repo = CaseDashboardRepository(session)
    cid = uuid4()
    repo.list_approved_quote_revenue([cid])
    sql = session.executed[0]
    assert 'latest.mx = pv.version_number' in sql
    assert "version_status = N'Approved'" in sql
    assert 't.version_number' not in sql


def test_list_approved_quote_picks_latest_approved_not_latest_overall():
    """Approved quote must follow max Approved version_number, not max version overall."""
    c1 = uuid4()
    # SQL returns only latest Approved row (v1 Approved) even when v2 Submitted exists in DB.
    scripted = {
        'approved_quotes': [
            {
                'case_id': c1,
                'total_revenue': Decimal('500000'),
                'version_number': 1,
                'version_id': uuid4(),
            },
        ],
    }
    session = CaptureSQLSession(scripted)
    repo = CaseDashboardRepository(session)
    out = repo.list_approved_quote_revenue([c1])
    row = out[str(c1).lower()]
    assert row['version_number'] == 1
    assert row['total_revenue'] == Decimal('500000')


def test_list_approved_quote_empty_case_ids():
    session = CaptureSQLSession()
    repo = CaseDashboardRepository(session)
    assert repo.list_approved_quote_revenue([]) == {}
    assert session.executed == []


def test_case_dashboard_service_wires_mixed_status_fields(monkeypatch):
    """list_context maps latest version fields independently of approved quote."""
    case_id = uuid4()
    case_row = {
        'case_id': case_id,
        'opportunity_id': '006TEST',
        'proposal_number': 'PX',
        'case_status': 'Returned',
        'created_by': uuid4(),
        'created_at': '2026-01-01',
    }

    class CasesRepo:
        def list(self, offset, limit):
            return [case_row]

    class Fin:
        def preview(self, _cid):
            return SimpleNamespace(provisional_total_revenue=Decimal('1200000'))

    session = CaptureSQLSession(
        {
            'assignments': [],
            'drafts': [{'case_id': case_id, 'vertical': 'Analytics', 'currency_code': 'USD', 'updated_at': None}],
            'latest_versions': [
                {'case_id': case_id, 'version_number': 2, 'version_status': 'Submitted'},
            ],
            'approved_quotes': [
                {
                    'case_id': case_id,
                    'total_revenue': Decimal('900000'),
                    'version_number': 1,
                    'version_id': uuid4(),
                },
            ],
        },
    )
    monkeypatch.setattr('price_track.services.case_dashboard.CaseRepository', lambda _s: CasesRepo())
    monkeypatch.setattr('price_track.services.case_dashboard.FinancialService', lambda _s, _p: Fin())

    ctx = CaseDashboardService(session, SimpleNamespace(user_id=uuid4())).list_context(limit=1)[0]
    assert ctx.latest_version_number == 2
    assert ctx.latest_version_status == 'Submitted'
    assert ctx.approved_quote_version_number == 1
    assert ctx.approved_quote_total_revenue == Decimal('900000')
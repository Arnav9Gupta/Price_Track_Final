"""Regression: HY104 probe resolves target by proposal_number, not opportunity_id."""
from uuid import UUID, uuid4

import pytest

from price_track.diagnostics.vfr_decimal_bind_probe import (
    ProbeAbort,
    TARGET_PROPOSAL_NUMBER,
    resolve_probe_target,
)

_CASE = UUID('e44070b4-c7cd-51a9-be17-f01816d3c9da')
_VERSION = UUID('76acb8cc-b087-4cb4-8288-469793639cb6')
_ACTOR = uuid4()
_GOV = uuid4()

_ELIGIBLE_ROW = {
    'case_id': str(_CASE),
    'proposal_number': 'PT5A-2026-0001',
    'opportunity_id': '006PT5A00000000001',
    'case_status': 'Draft',
    'version_id': str(_VERSION),
    'version_status': 'Provisional',
    'submitted_at': None,
    'captured_by': str(_ACTOR),
    'created_by': str(_ACTOR),
}


class _MappingsResult:
    def __init__(self, rows):
        self._rows = rows

    def mappings(self):
        return self

    def all(self):
        return list(self._rows)


class _ScalarSession:
    def __init__(self, *, eligible_rows, gov_rows=None):
        self.eligible_rows = eligible_rows
        self.gov_rows = gov_rows if gov_rows is not None else [{'governance_version_id': str(_GOV)}]
        self.last_params = None
        self.last_sql = None

    def execute(self, sql, params=None):
        self.last_sql = str(sql)
        self.last_params = params or {}
        if 'proposal_number = :proposal' in self.last_sql:
            return _MappingsResult(self.eligible_rows)
        return _MappingsResult([])

    def scalar(self, sql, params=None):
        if 'version_financial_result' in str(sql):
            return 0
        if 'approval_request' in str(sql):
            return 0
        return None


class _FakeGovernance:
    def __init__(self, session):
        pass

    def effective_versions(self):
        return [{'governance_version_id': str(_GOV)}]


def test_resolve_filters_proposal_number_not_opportunity_id(monkeypatch):
    session = _ScalarSession(eligible_rows=[_ELIGIBLE_ROW])
    monkeypatch.setattr(
        'price_track.diagnostics.vfr_decimal_bind_probe.GovernanceRepository',
        _FakeGovernance,
    )

    target, baseline = resolve_probe_target(session)

    assert session.last_params == {'proposal': TARGET_PROPOSAL_NUMBER}
    assert 'pc.proposal_number = :proposal' in session.last_sql
    assert 'pc.opportunity_id = :opp' not in session.last_sql
    assert target.proposal_number == 'PT5A-2026-0001'
    assert target.opportunity_id == '006PT5A00000000001'
    assert target.version_id == _VERSION
    assert baseline.version_status == 'Provisional'


def test_resolve_finds_row_when_proposal_and_opportunity_differ(monkeypatch):
    """Proposal label PT5A-2026-0001 must not be compared to Salesforce opportunity_id."""
    row = dict(_ELIGIBLE_ROW)
    row['proposal_number'] = 'DEMO-PROP-99'
    row['opportunity_id'] = '006UNRELATED00001'
    session = _ScalarSession(eligible_rows=[row])
    monkeypatch.setattr(
        'price_track.diagnostics.vfr_decimal_bind_probe.TARGET_PROPOSAL_NUMBER',
        'DEMO-PROP-99',
    )
    monkeypatch.setattr(
        'price_track.diagnostics.vfr_decimal_bind_probe.GovernanceRepository',
        _FakeGovernance,
    )
    target, _ = resolve_probe_target(session)
    assert target.opportunity_id == '006UNRELATED00001'
    assert session.last_params['proposal'] == 'DEMO-PROP-99'


def test_resolve_aborts_when_ambiguous(monkeypatch):
    session = _ScalarSession(eligible_rows=[_ELIGIBLE_ROW, dict(_ELIGIBLE_ROW, version_id=str(uuid4()))])
    monkeypatch.setattr(
        'price_track.diagnostics.vfr_decimal_bind_probe.GovernanceRepository',
        _FakeGovernance,
    )
    with pytest.raises(ProbeAbort, match='Ambiguous probe target'):
        resolve_probe_target(session)


def test_resolve_aborts_when_no_rows(monkeypatch):
    session = _ScalarSession(eligible_rows=[])
    monkeypatch.setattr(
        'price_track.diagnostics.vfr_decimal_bind_probe.GovernanceRepository',
        _FakeGovernance,
    )
    with pytest.raises(ProbeAbort, match='No eligible Provisional version for proposal_number'):
        resolve_probe_target(session)
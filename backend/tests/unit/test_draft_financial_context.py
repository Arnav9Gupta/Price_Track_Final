from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

from price_track.services.draft_financial_context import (
    resolve_draft_financial_context,
    scenario_financial_snapshot_from_row,
)


class _OppReader:
    def __init__(self, opportunity):
        self._opportunity = opportunity

    def list_by_opportunity_ids(self, ids):
        return [self._opportunity] if self._opportunity else []


class _Session:
    def __init__(self, meta, cola_pct=None, region_ref='India', draft_cola_display=None):
        self.meta = meta
        self.cola_pct = cola_pct
        self.region_ref = region_ref
        self._cola_table = cola_pct is not None
        self.draft_cola_display = draft_cola_display if draft_cola_display is not None else (
            float(cola_pct) * 100 if cola_pct is not None else None
        )

    def scalar(self, query, params=None):
        sql = str(query)
        if 'OBJECT_ID' in sql and 'case_event' in sql:
            return 1
        if 'MAX(version_number)' in sql or 'pricing_version' in sql:
            return None
        if 'FROM dbo.auth_users' in sql:
            return None
        return None

    def execute(self, query, params=None):
        sql = str(query)
        if 'FROM pt.case_event' in sql:
            return SimpleNamespace(
                mappings=lambda: SimpleNamespace(
                    first=lambda: {
                        'event_id': uuid4(),
                        'details_json': '{"version_number": 1, "cola_pct": '
                        + str(self.draft_cola_display if self.draft_cola_display is not None else 'null')
                        + '}',
                        'occurred_at': None,
                        'actor_user_id': uuid4(),
                    }
                    if self.draft_cola_display is not None
                    else None,
                ),
            )
        if 'FROM pt.pricing_case' in sql and 'opportunity_id' in sql:
            return SimpleNamespace(
                mappings=lambda: SimpleNamespace(
                    first=lambda: {'opportunity_id': self.meta.get('opportunity_id')},
                ),
            )
        if 'draft_status' in sql and 'working_draft' in sql:
            return SimpleNamespace(scalar=lambda: 'Editable')
        if 'FROM pt.working_draft' in sql:
            return SimpleNamespace(mappings=lambda: SimpleNamespace(first=lambda: self.meta))
        if 'FROM pt.vertical_gm_ratio' in sql:
            vertical = (params or {}).get('v')
            ratios = {
                'TMT': {
                    'onshore_gm_ratio': Decimal('0.720952'),
                    'offshore_gm_ratio': Decimal('0.825735'),
                    'overall_gm_ratio': Decimal('0.816383'),
                },
                'HLS - CI': {
                    'onshore_gm_ratio': Decimal('0.8'),
                    'offshore_gm_ratio': Decimal('0.8'),
                    'overall_gm_ratio': Decimal('0.8'),
                },
                'CI': {
                    'onshore_gm_ratio': Decimal('0.8'),
                    'offshore_gm_ratio': Decimal('0.8'),
                    'overall_gm_ratio': Decimal('0.8'),
                },
            }.get(vertical)
            return SimpleNamespace(mappings=lambda: SimpleNamespace(first=lambda: ratios))
        if 'SELECT 1' in sql and 'vertical_gm_ratio' in sql:
            return SimpleNamespace(first=lambda: None)
        if 'FROM sys.tables' in sql and 'vertical_gm_ratio' in sql:
            return SimpleNamespace(first=lambda: None)
        if 'FROM pt.cola_rule' in sql and 'LOWER' in sql:
            return SimpleNamespace(scalar_one_or_none=lambda: self.region_ref)
        if 'FROM pt.cola_rule' in sql and 'TOP (1)' in sql:
            return SimpleNamespace(
                mappings=lambda: SimpleNamespace(
                    first=lambda: {
                        'cola_rule_id': uuid4(),
                        'cola_pct': self.cola_pct,
                    }
                    if self.cola_pct is not None
                    else None,
                ),
            )
        if 'FROM sys.columns' in sql:
            return SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: []))
        return SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: []), scalar_one_or_none=lambda: None)


def test_renewal_cola_from_opportunity_region():
    case_id = uuid4()
    draft_id = uuid4()
    meta = {
        'discount_pct': Decimal('0.05'),
        'vertical': 'TMT',
        'opportunity_id': 'OPP-1',
    }
    opportunity = {'opportunity_type': 'Renewal', 'region': 'India'}
    session = _Session(meta, cola_pct=Decimal('0.07'), draft_cola_display=7)
    reader = _OppReader(opportunity)
    ctx = resolve_draft_financial_context(session, case_id, draft_id, opportunity_reader=reader)
    assert ctx['is_renewal'] is True
    assert ctx['cola_fraction'] == Decimal('0.07')
    assert not any('version' in b.lower() for b in ctx['context_blockers'])


def test_expansion_zero_cola():
    case_id = uuid4()
    draft_id = uuid4()
    meta = {'discount_pct': None, 'vertical': 'CI', 'opportunity_id': 'OPP-2'}
    session = _Session(meta, cola_pct=Decimal('0.07'))
    reader = _OppReader({'opportunity_type': 'Expansion', 'region': 'US'})
    ctx = resolve_draft_financial_context(session, case_id, draft_id, opportunity_reader=reader)
    assert ctx['is_renewal'] is False
    assert ctx['cola_fraction'] is None


def test_scenario_snapshot_restores_frozen_cola():
    frozen = scenario_financial_snapshot_from_row(
        {
            'is_renewal_snapshot': True,
            'cola_fraction_snapshot': Decimal('0.06'),
            'project_vertical_snapshot': 'HLS',
            'discount_pct': Decimal('0.1'),
        },
    )
    assert frozen is not None
    assert frozen['is_renewal'] is True
    assert frozen['cola_fraction'] == Decimal('0.06')
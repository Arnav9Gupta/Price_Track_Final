"""Cross-database live summary mapping (no SQL Server)."""
from datetime import datetime, timezone
from uuid import UUID
from types import SimpleNamespace

from price_track.services.live_pricing_cases import LivePricingCaseService


class _CaseRepo:
    def list(self, offset, limit):
        return [
            {
                'case_id': UUID('fe1b7ef1-d27e-5274-bb85-1c28481e6239'),
                'case_display_id': 'PT-0011',
                'opportunity_id': '006PT5A000000000011',
                'proposal_number': 'PT5A-2026-0011',
                'case_status': 'Approved',
                'created_by': UUID('00000000-0000-0000-0000-000000000099'),
                'created_at': datetime(2026, 11, 24, tzinfo=timezone.utc).replace(tzinfo=None),
            },
            {
                'case_id': UUID('d6664878-5e84-55b0-9ae3-a640a887a41d'),
                'opportunity_id': '006PT5A000000000099',
                'proposal_number': 'PT5A-2026-0099',
                'case_status': 'Draft',
                'created_by': UUID('00000000-0000-0000-0000-000000000099'),
                'created_at': datetime(2026, 11, 24, tzinfo=timezone.utc).replace(tzinfo=None),
            },
        ]


class _OppReader:
    def __init__(self, rows):
        self._rows = rows
        self.called_with = None

    def list_by_opportunity_ids(self, ids):
        self.called_with = ids
        return self._rows


class _Dashboard:
    def list_context(self, **kwargs):
        return []


def test_live_summary_matches_opportunity_by_normalized_id():
    opportunity = {
        'opportunity_id': '006PT5A000000000011',
        'proposal_number': 'PT5A-2026-0011',
        'name': 'Fictional Expansion Opportunity 11',
        'stage': 'Discovery',
        'owner_id': None,
        'account_name': 'Fictional Account 04',
        'order_value': '238000',
        'opportunity_type': 'Expansion',
        'engagement_model': None,
        'primary_capability': 'Fictional Cloud Delivery',
        'sub_vertical': None,
        'region': 'Europe',
        'close_date': None,
        'owner_name': None,
        'project_tenure': None,
    }
    reader = _OppReader([opportunity])
    svc = LivePricingCaseService.__new__(LivePricingCaseService)
    svc.cases = _CaseRepo()
    svc.opportunities = reader
    svc.dashboard = _Dashboard()

    rows = svc.list_summaries()
    assert reader.called_with == ['006PT5A000000000011', '006PT5A000000000099']
    assert len(rows) == 2
    assert rows[0].opportunity is not None
    assert rows[0].opportunity.name == 'Fictional Expansion Opportunity 11'
    assert rows[0].opportunity.account_name == 'Fictional Account 04'
    assert rows[1].opportunity is None
"""New pricing cases persist creation history events."""
from contextlib import contextmanager
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
from uuid import uuid4

from price_track.services.cases import CaseService
from tests.unit.test_pricing_case_create_authorization import OpportunitySource, _payload


class CaseRepoStub:
    def __init__(self):
        self.by_opp = None
        self.inserted_case = None
        self.inserted_draft = None

    def by_opportunity(self, opportunity_id):
        return self.by_opp

    def insert_case(self, row):
        self.inserted_case = row

    def insert_draft(self, row):
        self.inserted_draft = row

    def get(self, case_id):
        if self.inserted_case and str(self.inserted_case['case_id']) == str(case_id):
            return {**self.inserted_case}
        return None


@contextmanager
def noop_tx(session):
    yield session


def test_create_writes_pricing_case_and_initial_draft_events():
    principal = MagicMock(user_id=uuid4())
    session = MagicMock()
    session.scalar.return_value = 1
    repo = CaseRepoStub()
    service = CaseService(session, OpportunitySource())

    @contextmanager
    def capture_tx(_session):
        yield _session

    with (
        patch('price_track.services.cases.CaseRepository', return_value=repo),
        patch('price_track.services.cases.price_transaction', capture_tx),
        patch('price_track.services.cases.record_case_event', side_effect=lambda *a, **k: True) as record,
    ):
        out = service.create(_payload(), principal)
    assert out['case_id']
    assert record.call_count == 2
    types = [c.kwargs['event_type'] for c in record.call_args_list]
    assert types == ['PricingCaseCreated', 'InitialWorkingDraftCreated']
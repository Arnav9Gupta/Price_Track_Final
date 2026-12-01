from types import SimpleNamespace
from uuid import uuid4

from price_track.repositories.financial_access import FinancialAccessRepository
from price_track.security.case_permissions import PRICING_FINANCIAL_VIEW


def test_hr_email_never_financial():
    repo = FinancialAccessRepository(None)
    uid = uuid4()
    assert repo.user_can_view_costs(uid, email='hr.spoc1@example.com') is False


def test_canonical_permission_key_default():
    repo = FinancialAccessRepository(SimpleNamespace(
        execute=lambda *_a, **_k: SimpleNamespace(scalar_one_or_none=lambda: None),
        scalar=lambda *_a, **_k: None,
    ))
    assert repo.canonical_permission_key() == PRICING_FINANCIAL_VIEW
"""Extended Opportunity fields remain optional for backward-compatible API clients."""
from price_track.schemas.cases import Opportunity


def test_minimal_opportunity_response():
    row = Opportunity(opportunity_id='006TEST', proposal_number='P1', name='Test', stage='Discovery', owner_id=None)
    dumped = row.model_dump()
    assert dumped['opportunity_id'] == '006TEST'
    assert dumped['account_name'] is None


def test_full_opportunity_fields():
    row = Opportunity(
        opportunity_id='006TEST',
        account_name='Globex',
        order_value='$100,000',
        opportunity_type='Renewal',
        engagement_model='Program',
        primary_capability='Data Engineering',
        sub_vertical='BU-2',
        region='US',
        owner_name='Priya Menon',
        project_tenure='12 months',
    )
    assert row.engagement_model == 'Program'
from decimal import Decimal as D
from uuid import uuid4

from price_track.schemas.scenarios import ScenarioLine


def test_scenario_line_accepts_legacy_category_without_dropdown_validation():
    """Historical scenario snapshots may retain pre-roster labels; reads must not fail."""
    line = ScenarioLine(
        delivery_side='Onshore',
        category_snapshot='Fictional Data Science',
        role_ref='Fictional Data Science',
        experience_snapshot='3-5 yrs',
        people=D('2'),
        months=D('6'),
        billability_pct=D('0.8'),
        unused_capacity_covered=True,
        effective_cost_rate=D('50'),
        effective_price_rate=D('100'),
        rate_currency='USD',
    )
    assert line.category_snapshot == 'Fictional Data Science'


def test_scenario_line_accepts_roster_values():
    line = ScenarioLine(
        delivery_side='Offshore',
        category_snapshot='AIML',
        role_ref='Senior Analyst',
        experience_snapshot='6-9 yrs',
        people=D('1'),
        months=D('3'),
        billability_pct=D('1'),
        unused_capacity_covered=False,
        effective_cost_rate=D('40'),
        effective_price_rate=D('80'),
        rate_currency='USD',
        scenario_resource_id=uuid4(),
    )
    assert line.role_ref == 'Senior Analyst'
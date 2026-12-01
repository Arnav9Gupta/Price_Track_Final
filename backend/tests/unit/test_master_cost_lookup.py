from decimal import Decimal as D


def test_suggestion_absent_when_effective_rate_saved():
    from price_track.calculations.master_cost_lookup import master_cost_suggestion_message

    class _Session:
        def scalar(self, *args, **kwargs):
            return 1

    msg = master_cost_suggestion_message(
        _Session(),
        delivery_side='Onshore',
        category_snapshot='AIML',
        role_ref='Analyst',
        experience_snapshot='3-5 yrs',
        effective_cost_rate=D('55'),
    )
    assert msg is None
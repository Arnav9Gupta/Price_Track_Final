
"""Unit tests for Step 6E financial effort preview."""

from decimal import Decimal as D
from uuid import uuid4

from price_track.services.financial import preview_inputs


def resource(side, people, cost=50, price=100, *, covered=False):
    return {
        "draft_resource_id": uuid4(),
        "delivery_side": side,
        "people": D(str(people)),
        "months": D("6"),
        "billability_pct": D("0.8"),
        "effective_cost_rate": D(str(cost)),
        "effective_price_rate": D(str(price)),
        "unused_capacity_covered": covered,
        "rate_currency": "USD",
    }


def test_regional_aggregation():
    result = preview_inputs(
        uuid4(),
        D("160"),
        [
            resource("Onshore", 2),
            resource("Offshore", 3),
        ],
    )

    # Onshore calculations
    assert (
        result.regions["Onshore"]["committed_hours"]
        == D("1920")
    )

    assert (
        result.regions["Onshore"]["billable_hours"]
        == D("1536")
    )

    # Offshore calculations
    assert (
        result.regions["Offshore"]["committed_hours"]
        == D("2880")
    )

    assert (
        result.regions["Offshore"]["billable_hours"]
        == D("2304")
    )

    # Financial totals remain intentionally blocked.
    assert result.status == "blocked"
    assert result.total_cost is None


def test_missing_effective_rate():
    row = resource("Onshore", 2)

    row["effective_cost_rate"] = None

    result = preview_inputs(
        uuid4(),
        D("160"),
        [row],
    )

    assert any(
        "Missing effective rates" in blocker
        for blocker in result.blockers
    )

    assert result.status == "blocked"

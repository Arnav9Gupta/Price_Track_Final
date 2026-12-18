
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


def test_bench_loading_pct_affects_preview_totals():
    rows = [
        resource("Onshore", 2),
    ]
    base = preview_inputs(
        uuid4(),
        D("160"),
        rows,
        bench_loading_pct=D("0.05"),
        saved_additional_cost=D("0"),
        saved_cost_items=0,
    )
    higher = preview_inputs(
        uuid4(),
        D("160"),
        rows,
        bench_loading_pct=D("0.10"),
        saved_additional_cost=D("0"),
        saved_cost_items=0,
    )
    assert base.provisional_bench_base_cost is not None
    assert higher.provisional_bench_base_cost == base.provisional_bench_base_cost * 2


def test_missing_effective_rate():
    row = resource("Onshore", 2)

    row["effective_cost_rate"] = None

    result = preview_inputs(
        uuid4(),
        D("160"),
        [row],
    )

    assert any(
        "Missing effective rates" in blocker or "Cost $/hr and Price $/hr are required" in blocker
        for blocker in result.blockers
    )

    assert result.status == "blocked"

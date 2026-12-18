import pytest
from fastapi import HTTPException

from price_track.policies.scenario_resource_rates import (
    humanize_missing_rate_blocker,
    humanize_preview_blockers,
    missing_rate_message,
    validate_snapshot_resources_have_rates,
)
from price_track.schemas.scenarios import ScenarioCreate, ScenarioLine, ScenarioCost
from decimal import Decimal
from uuid import uuid4


def test_missing_rate_message_format():
    row = {
        'delivery_side': 'Onshore',
        'category_snapshot': 'BI',
        'role_ref': 'Analyst',
        'experience_snapshot': '10+ yrs',
    }
    assert 'Onshore — BI Analyst (10+ yrs)' in missing_rate_message(row)


def test_validate_snapshot_resources_have_rates_rejects_null_rates():
    with pytest.raises(HTTPException) as err:
        validate_snapshot_resources_have_rates(
            [
                {
                    'delivery_side': 'Onshore',
                    'category_snapshot': 'BI',
                    'role_ref': 'Analyst',
                    'experience_snapshot': '10+ yrs',
                    'effective_cost_rate': None,
                    'effective_price_rate': Decimal('100'),
                },
            ],
        )
    assert err.value.status_code == 422
    assert 'Cost $/hr and Price $/hr are required' in str(err.value.detail)


def test_humanize_missing_rate_blocker_replaces_uuid():
    row = {
        'draft_resource_id': 'af4b9a47-76b5-4585-aed3-bd180f9c7361',
        'delivery_side': 'Onshore',
        'category_snapshot': 'BI',
        'role_ref': 'Analyst',
        'experience_snapshot': '10+ yrs',
    }
    msg = humanize_missing_rate_blocker(
        'Missing effective rates for resource af4b9a47-76b5-4585-aed3-bd180f9c7361',
        [row],
    )
    assert 'BI Analyst' in msg
    assert 'af4b9a47' not in msg


def test_humanize_preview_blockers_dedupes():
    rows = [
        {
            'draft_resource_id': '1',
            'delivery_side': 'Onshore',
            'category_snapshot': 'BI',
            'role_ref': 'Analyst',
            'experience_snapshot': '10+ yrs',
        },
    ]
    out = humanize_preview_blockers(
        [
            'Missing effective rates for resource 1',
            'Missing effective rates for resource 1',
        ],
        rows,
    )
    assert len(out) == 1


def test_scenario_create_schema_requires_effective_rates():
    rid = uuid4()
    with pytest.raises(ValueError, match='Cost \\$/hr and Price \\$/hr are required'):
        ScenarioCreate.model_validate(
            {
                'scenario_name': 'Scenario 9',
                'expected_draft_revision': 'a' * 64,
                'resources': [
                    {
                        'delivery_side': 'Onshore',
                        'category_snapshot': 'BI',
                        'role_ref': 'Analyst',
                        'experience_snapshot': '10+ yrs',
                        'people': '1',
                        'months': '1',
                        'billability_pct': '1',
                        'unused_capacity_covered': True,
                        'scenario_resource_id': str(rid),
                    },
                ],
                'additional_costs': [
                    {
                        'cost_type_id': str(uuid4()),
                        'quantity': '0',
                        'unit_cost': '0',
                        'months': '0',
                    },
                ],
            },
        )
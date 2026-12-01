from uuid import uuid4

import pytest
from pydantic import ValidationError

from price_track.schemas.resources import ResourceCreate, ResourcePatch


def _valid_payload(**overrides):
    base = dict(
        delivery_side='Onshore',
        category_snapshot='Analytics',
        role_ref='Analyst',
        experience_snapshot='3-5 yrs',
        people='2',
        months='6',
        billability_pct='0.8',
        unused_capacity_covered=False,
    )
    base.update(overrides)
    return base


def test_resource_create_accepts_live_dropdowns():
    row = ResourceCreate(**_valid_payload())
    assert row.category_snapshot == 'Analytics'
    assert row.experience_snapshot == '3-5 yrs'


def test_resource_create_rejects_invalid_role():
    with pytest.raises(ValidationError):
        ResourceCreate(**_valid_payload(role_ref='Custom Engineer'))


def test_resource_create_rejects_invalid_category():
    with pytest.raises(ValidationError):
        ResourceCreate(**_valid_payload(category_snapshot='AI/ML'))


def test_resource_create_normalizes_experience_en_dash():
    row = ResourceCreate(**_valid_payload(experience_snapshot='3\u20135 yrs'))
    assert row.experience_snapshot == '3-5 yrs'


def test_resource_patch_allows_partial_people_only():
    ResourcePatch(people='3')


def test_resource_patch_rejects_invalid_role_when_set():
    with pytest.raises(ValidationError):
        ResourcePatch(role_ref='Principal')


def test_response_round_trip_fields():
    payload = ResourceCreate(**_valid_payload())
    from price_track.schemas.resources import ResourceResponse

    row = ResourceResponse(**payload.model_dump(), draft_resource_id=uuid4(), draft_id=uuid4())
    assert row.category_snapshot == 'Analytics'


def test_response_accepts_legacy_sql_estimation_labels():
    from price_track.schemas.resources import ResourceResponse

    row = ResourceResponse(
        draft_resource_id=uuid4(),
        draft_id=uuid4(),
        delivery_side='Onshore',
        category_snapshot=None,
        role_ref='Fictional Data Engineering',
        experience_snapshot='Example Mid',
        people='1',
        months='1',
        billability_pct='0.8',
        unused_capacity_covered=False,
    )
    assert row.role_ref == 'Fictional Data Engineering'
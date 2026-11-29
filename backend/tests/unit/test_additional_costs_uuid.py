"""Offline regression tests for Additional Costs UUID eligibility checks."""
from uuid import UUID

import pytest

from price_track.uuid_canonical import coerce_uuid, uuid_key
from price_track.repositories.scenarios import ScenarioRepository


PT5B_1_LOWER = UUID('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa')
PT5B_1_UPPER = 'AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAAAA'
PT5B_5 = UUID('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb')


def test_string_set_comparison_mismatch_documents_bug():
    """Raw str() from SQL (upper) vs Pydantic str(uuid) (lower) used to fail membership."""
    eligible_strings = {PT5B_1_UPPER}
    payload_keys = [str(PT5B_1_LOWER)]
    assert payload_keys[0] != PT5B_1_UPPER
    assert not set(payload_keys) <= eligible_strings


def test_coerce_uuid_case_insensitive_membership():
    eligible = {coerce_uuid(PT5B_1_UPPER)}
    payload = [coerce_uuid(PT5B_1_LOWER)]
    assert len(set(payload)) == len(payload)
    assert set(payload) <= eligible


def test_duplicate_detection_uses_uuid_identity():
    keys = [PT5B_1_LOWER, PT5B_1_UPPER]
    coerced = [coerce_uuid(k) for k in keys]
    assert len(set(coerced)) != len(coerced)


def test_ineligible_type_rejected():
    eligible = {PT5B_1_LOWER}
    payload = [PT5B_5]
    assert not set(payload) <= eligible


def test_invalid_uuid_raises():
    with pytest.raises(ValueError):
        coerce_uuid('not-a-valid-uuid')


def test_apply_costs_matches_uppercase_existing_row_to_lowercase_payload():
    class Recorder:
        def __init__(self):
            self.statements = []

        def execute(self, statement, params):
            self.statements.append((str(statement), params))
            return None

    recorder = Recorder()
    repo = ScenarioRepository(recorder)
    draft_id = UUID('cccccccc-cccc-4ccc-8ccc-cccccccccccc')
    actor = UUID('dddddddd-dddd-4ddd-8ddd-dddddddddddd')
    existing = [
        {
            'draft_cost_id': UUID('eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee'),
            'cost_type_id': PT5B_1_UPPER,
        }
    ]
    costs = [
        {
            'cost_type_id': str(PT5B_1_LOWER),
            'quantity': '2',
            'unit_cost': '100',
            'months': '3',
            'total': '600',
        }
    ]
    repo.apply_costs(draft_id, existing, costs, {PT5B_1_UPPER}, actor)
    updates = [params for sql, params in recorder.statements if 'UPDATE pt.draft_additional_cost' in sql]
    assert len(updates) == 1
    assert updates[0]['id'] == str(existing[0]['draft_cost_id'])


def test_uuid_key_is_lowercase():
    assert uuid_key(PT5B_1_UPPER) == str(PT5B_1_LOWER)
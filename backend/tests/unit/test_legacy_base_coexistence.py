"""LegacyBase reclassify does not satisfy complete_base_exists — new Base may be captured."""
from uuid import uuid4

from price_track.services.scenario_snapshot_completeness import complete_base_exists


class _FakeRepo:
  def __init__(self, base_row, complete: bool):
      self._base_row = base_row
      self._complete = complete

  def base_scenario(self, case_id):
      return self._base_row

  def header(self, case_id, scenario_id):
      return {'scenario_kind': 'LegacyBase', 'snapshot_contract_version': None, 'captured_draft_revision': None,
              'input_fingerprint': 'fp'}

  def resources(self, scenario_id):
      return []

  def costs(self, scenario_id):
      return []

  def result(self, scenario_id):
      return {'hours_per_month': None, 'bench_loading_pct': None, 'discount_pct': None, 'currency_code': 'USD',
              'calculation_revision': 'X'}


def test_legacy_base_row_does_not_count_as_complete_base():
    case_id = uuid4()
    repo = _FakeRepo({'scenario_id': str(uuid4()), 'scenario_kind': 'LegacyBase'}, complete=False)
    assert complete_base_exists(repo, case_id) is False
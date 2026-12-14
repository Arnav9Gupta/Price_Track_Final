"""version_financial_result must include result_id, calculator_revision, cm_pct, calculated_at."""
from decimal import Decimal
from uuid import uuid4

from price_track.calculations.approved_core import CALCULATION_REVISION_LABEL
from price_track.repositories.approval_writes import ApprovalWriteRepository


class _Schema:
    _columns = {
        'result_id': {'nullable': False},
        'version_id': {'nullable': False},
        'onshore_cost': {'nullable': False},
        'offshore_cost': {'nullable': False},
        'bench_cost': {'nullable': False},
        'additional_cost': {'nullable': False},
        'total_cost': {'nullable': False},
        'total_revenue': {'nullable': False},
        'calculator_revision': {'nullable': False},
        'calculated_at': {'nullable': False},
        'cm_pct': {'nullable': True},
        'total_projected_gm_pct': {'nullable': True},
    }

    def column_exists(self, table: str, column: str) -> bool:
        return column in self._columns

    def column_meta(self, table: str, column: str) -> dict | None:
        return self._columns.get(column)

    def validate_insert_payload(self, table: str, payload: dict) -> None:
        pass


class _Session:
    def __init__(self):
        self.last_params = None
        self._object_id = 1

    def scalar(self, sql, params=None):
        if 'OBJECT_ID' in str(sql):
            return self._object_id
        return None

    def execute(self, sql, params=None):
        self.last_params = params
        return None


def test_insert_sets_mandatory_metadata_columns():
    session = _Session()
    repo = ApprovalWriteRepository(session)
    repo._schema = _Schema()
    repo.insert_version_financial_result(
        version_id=uuid4(),
        amounts={
            'onshore_cost': Decimal('1'),
            'offshore_cost': Decimal('2'),
            'bench_cost': Decimal('3'),
            'additional_cost': Decimal('4'),
            'total_cost': Decimal('10'),
            'total_revenue': Decimal('20'),
            'cm_pct': Decimal('0.3897'),
            'total_projected_gm_pct': Decimal('0.318'),
            'calculator_revision': CALCULATION_REVISION_LABEL,
        },
    )
    assert session.last_params['result_id']
    assert session.last_params['calculator_revision'] == CALCULATION_REVISION_LABEL
    assert session.last_params['calculated_at'] is not None
    assert session.last_params['cm_pct'] == Decimal('0.3897')
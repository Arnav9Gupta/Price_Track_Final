"""version_financial_result must include result_id, calculator_revision, cm_pct, calculated_at."""
from decimal import Decimal
from uuid import uuid4

from price_track.calculations.approved_core import CALCULATION_REVISION_LABEL
from price_track.repositories.approval_writes import ApprovalWriteRepository


class _Schema:
    from price_track.repositories.sql_decimal_persistence import SqlDecimalColumn

    _money = SqlDecimalColumn(19, 4)
    _pct = SqlDecimalColumn(11, 6)
    _columns = {
        'result_id': {'nullable': False, 'type_name': 'uniqueidentifier'},
        'version_id': {'nullable': False, 'type_name': 'uniqueidentifier'},
        'onshore_cost': {'nullable': False, 'type_name': 'decimal', 'precision': 19, 'scale': 4},
        'offshore_cost': {'nullable': False, 'type_name': 'decimal', 'precision': 19, 'scale': 4},
        'bench_cost': {'nullable': False, 'type_name': 'decimal', 'precision': 19, 'scale': 4},
        'additional_cost': {'nullable': False, 'type_name': 'decimal', 'precision': 19, 'scale': 4},
        'total_cost': {'nullable': False, 'type_name': 'decimal', 'precision': 19, 'scale': 4},
        'total_revenue': {'nullable': False, 'type_name': 'decimal', 'precision': 19, 'scale': 4},
        'calculator_revision': {'nullable': False, 'type_name': 'nvarchar'},
        'calculated_at': {'nullable': False, 'type_name': 'datetime2'},
        'cm_pct': {'nullable': True, 'type_name': 'decimal', 'precision': 11, 'scale': 6},
        'total_projected_gm_pct': {'nullable': True, 'type_name': 'decimal', 'precision': 11, 'scale': 6},
    }

    def column_exists(self, table: str, column: str) -> bool:
        return column in self._columns

    def column_meta(self, table: str, column: str) -> dict | None:
        return self._columns.get(column)

    def decimal_spec(self, table: str, column: str):
        meta = self.column_meta(table, column)
        if not meta or meta.get('type_name') != 'decimal':
            return None
        return self._pct if column in ('cm_pct', 'total_projected_gm_pct') else self._money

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
    assert session.last_params['cm_pct'] == Decimal('0.389700')
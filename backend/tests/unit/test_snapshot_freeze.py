"""Real freeze() immutability — no mocks."""
from datetime import datetime, timezone
from decimal import Decimal
from types import MappingProxyType
from uuid import uuid4

import pytest

from price_track.services.snapshots import SnapshotFreezeError, freeze


def test_freeze_plain_dict():
    frozen = freeze({'a': Decimal('1.5'), 'b': {'c': 2}})
    assert isinstance(frozen, MappingProxyType)
    assert frozen['a'] == Decimal('1.5')
    assert isinstance(frozen['b'], MappingProxyType)
    assert frozen['b']['c'] == 2


def test_freeze_mapping_proxy_type_idempotent():
    inner = freeze({'x': (1, 2)})
    again = freeze(inner)
    assert isinstance(again, MappingProxyType)
    assert again['x'] == (1, 2)
    with pytest.raises(TypeError):
        again['z'] = 3


def test_freeze_nested_mapping_proxy_type():
    layer = MappingProxyType({'gm': 0.318162348113233933})
    payload = {'financial': layer, 'tags': ['a', 'b']}
    frozen = freeze(payload)
    assert isinstance(frozen['financial'], MappingProxyType)
    assert frozen['tags'] == ('a', 'b')


def test_freeze_json_float_becomes_decimal():
    saved = {
        'actual_overall_gm_pct': 0.318162348113233933,
        'provisional_total_revenue': 1859160.0,
    }
    frozen = freeze(saved)
    assert isinstance(frozen['actual_overall_gm_pct'], Decimal)
    assert frozen['actual_overall_gm_pct'] == Decimal(str(saved['actual_overall_gm_pct']))
    assert frozen['provisional_total_revenue'] == Decimal('1859160.0')


def test_freeze_preserves_uuid_and_datetime():
    uid = uuid4()
    ts = datetime(2026, 12, 15, tzinfo=timezone.utc)
    frozen = freeze({'id': uid, 'ts': ts})
    assert frozen['id'] is uid
    assert frozen['ts'] is ts


def test_freeze_unsupported_type_reports_path():
    bad = {'ok': Decimal('1'), 'bad': {'nested': object()}}
    with pytest.raises(SnapshotFreezeError) as err:
        freeze(bad)
    assert err.value.type_name == 'object'
    assert 'bad.nested' in err.value.path
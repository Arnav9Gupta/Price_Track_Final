from decimal import Decimal

import pytest

from price_track.domain.cola_pct import display_percent_to_storage, storage_to_display_percent


def test_storage_to_display_apac_active_rule():
    assert storage_to_display_percent(Decimal('0.030000')) == pytest.approx(3.0)


def test_display_to_storage_admin_seven_percent():
    assert display_percent_to_storage(7) == Decimal('0.07')


def test_display_to_storage_rejects_out_of_range():
    with pytest.raises(ValueError):
        display_percent_to_storage(150)
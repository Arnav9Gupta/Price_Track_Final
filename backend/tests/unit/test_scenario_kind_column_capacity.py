"""Byte-capacity rules mirrored by local_dev_scenario_kind_check_*.sql scripts."""


def legacy_base_utf16_le_bytes() -> int:
    return len('LegacyBase'.encode('utf-16-le'))


def scenario_kind_value_fits(max_length_bytes: int, *, required_bytes: int) -> bool:
    """SQL Server sys.columns.max_length for nvarchar(n) is bytes; -1 means MAX."""
    if max_length_bytes == -1:
        return True
    return max_length_bytes >= required_bytes


def test_legacy_base_requires_twenty_bytes():
    assert legacy_base_utf16_le_bytes() == 20


def test_nvarchar_16_column_fits_legacy_base():
    assert scenario_kind_value_fits(32, required_bytes=legacy_base_utf16_le_bytes())


def test_insufficient_nvarchar_8_rejects_legacy_base():
    assert not scenario_kind_value_fits(16, required_bytes=legacy_base_utf16_le_bytes())


def test_nvarchar_max_always_fits():
    assert scenario_kind_value_fits(-1, required_bytes=legacy_base_utf16_le_bytes())
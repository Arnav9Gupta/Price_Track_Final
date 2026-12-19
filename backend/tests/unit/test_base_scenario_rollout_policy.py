"""Rollout boundary and UTC normalization for Base Scenario capture."""
from datetime import datetime, timedelta, timezone

import pytest

from price_track.config import Settings, get_settings
from price_track.policies.base_scenario_policy import (
    PRICE_TRACK_CASE_CREATED_AT_NAIVE_IS_UTC,
    automatic_base_capture_enabled,
    case_eligible_for_base_capture,
    get_rollout_boundary,
    normalize_case_created_at,
    parse_rollout_utc,
)


@pytest.fixture(autouse=True)
def clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


ROLLOUT = parse_rollout_utc('2026-06-01T12:00:00Z')


def test_missing_rollout_disables_capture(monkeypatch):
    monkeypatch.delenv(
        'BASE_CAPTURE_ELIGIBLE_SINCE_UTC',
        raising=False,
    )

    configured = Settings(
        _env_file=None,
        app_env='test',
        sql_server_host='localhost',
        price_track_database='PriceTrack_Dev',
        project_track_database='sandbox_project-track',
        price_track_auth_method='windows',
        project_track_auth_method='windows',
        base_capture_eligible_since_utc=None,
    )

    get_settings.cache_clear()

    monkeypatch.setattr(
        'price_track.config.get_settings',
        lambda: configured,
    )

    assert get_rollout_boundary() is None

    assert automatic_base_capture_enabled() is False

    assert case_eligible_for_base_capture(
        {'created_at': datetime(2026, 7, 1)},
        rollout_utc=None,
    ) is False


def test_invalid_rollout_in_settings_raises():
    with pytest.raises(ValueError):
        Settings(
            _env_file=None,
            app_env='test',
            sql_server_host='localhost',
            price_track_database='PriceTrack_Dev',
            project_track_database='sandbox_project-track',
            price_track_auth_method='windows',
            project_track_auth_method='windows',
            base_capture_eligible_since_utc='not-a-timestamp',
        )


def test_case_before_after_and_at_rollout():
    assert case_eligible_for_base_capture(
        {'created_at': datetime(2026, 5, 31, 23, 59, 59)}, rollout_utc=ROLLOUT,
    ) is False
    assert case_eligible_for_base_capture(
        {'created_at': datetime(2026, 6, 1, 12, 0, 0)}, rollout_utc=ROLLOUT,
    ) is True
    assert case_eligible_for_base_capture(
        {'created_at': datetime(2026, 6, 2, 0, 0, 0)}, rollout_utc=ROLLOUT,
    ) is True


def test_timezone_aware_utc():
    aware = datetime(2026, 6, 1, 12, 0, 0, tzinfo=timezone.utc)
    assert normalize_case_created_at(aware) == datetime(2026, 6, 1, 12, 0, 0)
    assert case_eligible_for_base_capture({'created_at': aware}, rollout_utc=ROLLOUT) is True


def test_timezone_aware_non_utc_converts():
    eastern = timezone(timedelta(hours=-5))
    # 2026-06-01 07:00 EST == 2026-06-01 12:00 UTC
    local = datetime(2026, 6, 1, 7, 0, 0, tzinfo=eastern)
    assert case_eligible_for_base_capture({'created_at': local}, rollout_utc=ROLLOUT) is True
    before = datetime(2026, 6, 1, 6, 59, 59, tzinfo=eastern)
    assert case_eligible_for_base_capture({'created_at': before}, rollout_utc=ROLLOUT) is False


def test_naive_case_created_at_under_verified_utc_contract():
    assert PRICE_TRACK_CASE_CREATED_AT_NAIVE_IS_UTC is True
    naive = datetime(2026, 6, 1, 13, 0, 0)
    assert normalize_case_created_at(naive) == naive
    assert case_eligible_for_base_capture({'created_at': naive}, rollout_utc=ROLLOUT) is True


def test_ambiguous_naive_rollout_rejected():
    with pytest.raises(ValueError):
        parse_rollout_utc('2026-06-01T12:00:00')


def test_naive_created_at_fail_closed_when_utc_contract_unverified(monkeypatch):
    monkeypatch.setattr(
        'price_track.policies.base_scenario_policy.PRICE_TRACK_CASE_CREATED_AT_NAIVE_IS_UTC',
        False,
    )
    naive = datetime(2026, 6, 1, 13, 0, 0)
    assert normalize_case_created_at(naive) is None
    assert case_eligible_for_base_capture({'created_at': naive}, rollout_utc=ROLLOUT) is False


def test_november_2026_demo_cases_eligible_when_rollout_on_or_before_creation_day():
    boundary = parse_rollout_utc('2026-11-24T00:00:00Z')
    created = datetime(2026, 11, 24, 15, 30, 0)
    assert case_eligible_for_base_capture({'created_at': created}, rollout_utc=boundary) is True
    earlier_boundary = datetime(2026, 11, 23, 23, 59, 59)
    assert case_eligible_for_base_capture({'created_at': created}, rollout_utc=earlier_boundary) is True
    later_boundary = parse_rollout_utc('2026-11-25T00:00:00Z')
    assert case_eligible_for_base_capture({'created_at': created}, rollout_utc=later_boundary) is False


def test_settings_load_rollout(monkeypatch):
    """get_rollout_boundary reads validated Settings string without touching .env in tests."""
    configured = Settings(
        _env_file=None,
        app_env='test',
        sql_server_host='localhost',
        price_track_database='PriceTrack_Dev',
        project_track_database='sandbox_project-track',
        price_track_auth_method='windows',
        project_track_auth_method='windows',
        base_capture_eligible_since_utc='2026-06-01T12:00:00Z',
    )
    monkeypatch.setattr('price_track.config.get_settings', lambda: configured)
    boundary = get_rollout_boundary()
    assert boundary == datetime(2026, 6, 1, 12, 0, 0)
"""Source-text checks for step6g_p3_integration_test_disposable.sql (not SQL Server execution)."""
from pathlib import Path

SQL = (Path(__file__).resolve().parents[2] / 'migrations' / 'step6g_p3_integration_test_disposable.sql').read_text(
    encoding='utf-8'
)


def test_integration_script_blocks_price_track_dev():
    assert 'PriceTrack_Dev' in SQL
    assert 'NEVER RUN ON PriceTrack_Dev' in SQL or 'must not run on PriceTrack_Dev' in SQL


def test_mandatory_opportunity_01_and_02_fixtures_resolved_from_db():
    assert 'PT5A-2026-0001' in SQL
    assert 'PT5A-2026-0002' in SQL
    assert '@ReviewedFixtures' in SQL
    assert 'db782c22-9dfd-5746-9a6b-ef1ed00ef714' not in SQL
    assert '3BE140B0-3F04-48D7-BEAA-74BCA3849BEB' not in SQL


def test_complete_snapshot_uses_real_row_not_synthetic_uuid():
    assert '00000000-0000-0000-0000-000000000099' not in SQL
    assert 'complete_provisional_sp_denied_59203' in SQL


def test_abandon_removed_before_rollback_assertion():
    assert 'Expected pricing_version absent after abandon before rollback' in SQL
    assert 'payload hash mismatch after rollback' in SQL


def test_unauthorized_delete_expects_51011_only():
    assert 'unauthorized_delete_cleared_context' in SQL
    assert 'ERROR_NUMBER() = 51011' in SQL


def test_overall_fail_on_mandatory_fail_or_skip():
    assert 'Mandatory FAIL/SKIP not allowed' in SQL
    assert '#IntegrationResults' in SQL


def test_fin03_and_app_level_reported_as_skip():
    assert 'physical_v1_recapture_submit' in SQL
    assert 'app_level' in SQL
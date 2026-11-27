"""Focused static contract checks for the unapplied P2 SQL migration."""
from pathlib import Path


SQL = (Path(__file__).parents[2] / 'migrations' /
       'step6g_p2_provisional_versions.sql').read_text(encoding='utf-8')


def test_p2_migration_allows_capture_then_freezes_children():
    assert 'CREATE TABLE pt.version_provisional_result' in SQL
    assert 'AFTER INSERT,UPDATE,DELETE' in SQL
    assert 'JOIN pt.version_provisional_result f ON f.version_id=x.version_id' in SQL
    assert 'Finalized version resources are immutable' in SQL
    assert 'Finalized version costs are immutable' in SQL
    assert 'TR_version_provisional_result_guard' in SQL
    assert "financial_status=N'Blocked'" in SQL


def test_p2_migration_blocks_promotion_and_approval_paths():
    assert "d.version_status=N''Provisional''" in SQL
    assert 'i.version_status<>d.version_status' in SQL
    assert 'Provisional version promotion requires an approved workflow' in SQL
    assert 'TR_approval_request_no_provisional' in SQL
    assert 'TR_version_final_result_no_provisional' in SQL


def test_p2_migration_preserves_history_and_rolls_back_failure():
    assert 'BEGIN TRY' in SQL and 'BEGIN TRANSACTION' in SQL
    assert 'BEGIN CATCH' in SQL and 'ROLLBACK TRANSACTION' in SQL
    assert "version_status NOT IN (N'Submitted',N'Approved')" in SQL
    assert "version_status<>N'Provisional'" in SQL
    assert 'version_financial_result ALTER COLUMN' not in SQL
    assert 'UPDATE pt.pricing_version' not in SQL
    assert 'ALTER TABLE pt.pricing_version ALTER COLUMN governance_version_id uniqueidentifier NULL' in SQL


def test_p2_source_revision_uniqueness_is_explicit_policy():
    assert 'UX_version_source_revision' in SQL
    assert 'source_draft_id,captured_draft_revision' in SQL

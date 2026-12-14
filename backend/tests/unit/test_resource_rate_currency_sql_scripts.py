"""Static checks for USD rate_currency correction SQL scripts."""
from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parents[2] / 'migrations'


def _read(name: str) -> str:
    return (MIGRATIONS / name).read_text(encoding='utf-8')


def test_preview_script_targets_null_currency_on_usd_draft():
    sql = _read('local_dev_draft_resource_usd_rate_currency_preview.sql')
    assert 'rate_currency IS NULL' in sql
    assert "currency_code" in sql


def test_apply_script_has_confirm_gate_and_transaction():
    sql = _read('local_dev_draft_resource_usd_rate_currency_apply.sql')
    assert '@CONFIRM_APPLY' in sql
    assert 'BEGIN TRANSACTION' in sql
    assert 'ROLLBACK TRANSACTION' in sql
    assert 'rate_currency = @UsdDraftCurrency' in sql
    assert 'original_cost_rate IS NULL' in sql
    assert 'rate_source_ref IS NULL' in sql
"""FIN-03 migration script contracts (source-text assertions, not SQL Server integration)."""
from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parents[2] / 'migrations'


def test_fin03_apply_defaults_to_dry_run():
    sql = (MIGRATIONS / 'local_dev_working_draft_fin03_assumptions_apply.sql').read_text(encoding='utf-8')
    assert '@Execute bit = 0' in sql
    assert 'db782c22-9dfd-5746-9a6b-ef1ed00ef714' in sql
    assert '@AllowDisposableIntegrationTarget' in sql


def test_fin03_dry_run_creates_no_objects_before_execute_gate():
    sql = (MIGRATIONS / 'local_dev_working_draft_fin03_assumptions_apply.sql').read_text(encoding='utf-8')
    execute_pos = sql.index('IF @Execute = 0')
    create_pos = sql.index('CREATE TABLE dbo.pt_fin03_assumption_backup')
    assert execute_pos < create_pos


def test_fin03_apply_ddl_inside_transaction():
    sql = (MIGRATIONS / 'local_dev_working_draft_fin03_assumptions_apply.sql').read_text(encoding='utf-8')
    assert 'Backup table DDL is part of the controlled apply transaction' in sql
    txn_pos = sql.index('BEGIN TRANSACTION')
    create_pos = sql.index('CREATE TABLE dbo.pt_fin03_assumption_backup')
    assert txn_pos < create_pos


def test_fin03_eligibility_is_assumption_mismatch_only():
    sql = (MIGRATIONS / 'local_dev_working_draft_fin03_assumptions_apply.sql').read_text(encoding='utf-8')
    assert 'wd.bench_loading_pct IS NULL' in sql
    assert 'wd.calculation_revision <> @Fin03Revision' in sql


def test_fin03_rollback_uses_output_for_exact_rows():
    sql = (MIGRATIONS / 'local_dev_working_draft_fin03_assumptions_rollback.sql').read_text(encoding='utf-8')
    assert 'OUTPUT b.backup_id INTO @RestoredBackups' in sql
    assert 'legacy_backup_requires_force' in sql
    assert 'SYSUTCDATETIME()' in sql
    assert 'superseded_by_later_change_legacy' not in sql


def test_fin03_rollback_documents_updated_at_audit_stamp():
    sql = (MIGRATIONS / 'local_dev_working_draft_fin03_assumptions_rollback.sql').read_text(encoding='utf-8')
    assert 'new audit stamp' in sql.lower() or 'new audit stamp' in sql
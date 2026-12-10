"""FIN-03 migration script contracts (source-text assertions, not SQL Server integration)."""
from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parents[2] / 'migrations'


def test_fin03_apply_defaults_to_dry_run():
    sql = (MIGRATIONS / 'local_dev_working_draft_fin03_assumptions_apply.sql').read_text(encoding='utf-8')
    assert '@Execute bit = 0' in sql
    assert 'PT5A-2026-0001' in sql
    assert 'fin03_provisional_guard' in sql
    assert '59120' in sql
    assert '/* allowed */' not in sql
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


def test_fin03_bulk_defaults_to_dry_run():
    sql = (MIGRATIONS / 'local_dev_working_draft_fin03_assumptions_bulk_apply.sql').read_text(encoding='utf-8')
    assert '@Execute bit = 0' in sql
    assert '@ConfirmBulk bit = 0' in sql
    assert 'PT5A-2026-0006' not in sql.split('@TargetProposals')[1].split('DECLARE @EligibleCount')[0]
    assert 'PT5A-2026-0010' not in sql


def test_fin03_bulk_requires_draft_case_status_and_locked_proposals():
    sql = (MIGRATIONS / 'local_dev_working_draft_fin03_assumptions_bulk_apply.sql').read_text(encoding='utf-8')
    assert "pc.case_status = N'Draft'" in sql
    assert "wd.draft_status = N'Editable'" in sql
    assert '@ExpectedEligibleDrafts int = 7' in sql
    assert 'PT5A-2026-0003' not in sql.split('@TargetProposals')[1].split('DECLARE @EligibleCount')[0]


def test_fin03_bulk_backup_ddl_inside_transaction():
    sql = (MIGRATIONS / 'local_dev_working_draft_fin03_assumptions_bulk_apply.sql').read_text(encoding='utf-8')
    assert 'Backup table DDL is part of the controlled bulk apply transaction' in sql
    txn_pos = sql.index('BEGIN TRANSACTION')
    create_pos = sql.index('CREATE TABLE dbo.pt_fin03_assumption_backup')
    assert txn_pos < create_pos


def test_fin03_bulk_captures_working_draft_rowcount():
    sql = (MIGRATIONS / 'local_dev_working_draft_fin03_assumptions_bulk_apply.sql').read_text(encoding='utf-8')
    assert 'SET @RowsUpdated = @@ROWCOUNT' in sql
    assert 'applied_updated_at_token' in sql


def test_provisional_v1_inspection_is_read_only():
    sql = (MIGRATIONS / 'local_dev_provisional_v1_recovery_inspection.sql').read_text(encoding='utf-8')
    assert 'READ-ONLY' in sql
    body = sql.upper()
    assert 'UPDATE PT.' not in body and 'DELETE FROM' not in body
    assert 'INSERT INTO PT.' not in body
    assert 'PT5A-2026-0001' in sql
    assert 'guarded_recovery_eligibility' in sql
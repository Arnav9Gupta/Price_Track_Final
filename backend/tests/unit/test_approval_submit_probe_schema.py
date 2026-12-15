"""Schema preflight for approval submit rollback probe."""
from types import SimpleNamespace

import pytest

from price_track.diagnostics.approval_submit_probe_schema import (
    MANDATORY_PROBE_TABLES,
    collect_submit_probe_schema_issues,
    run_submit_probe_schema_preflight,
)


class _Abort(Exception):
    def __init__(self, message, *, exit_code=3):
        super().__init__(message)
        self.exit_code = exit_code


def _catalog(rows):
    class _Session:
        def execute(self, sql, params=None):
            sql_s = str(sql)
            if 'sys.tables' in sql_s and 'sys.columns' in sql_s:
                return SimpleNamespace(mappings=lambda: SimpleNamespace(all=lambda: rows))
            return SimpleNamespace(mappings=lambda: SimpleNamespace(all=lambda: []))

        def scalar(self, sql, params=None):
            if 'foreign_key_columns' in str(sql):
                return 1
            return None

    return _Session()


def _full_catalog_rows():
    out = []
    for spec in MANDATORY_PROBE_TABLES:
        for col in spec.columns:
            out.append({'table_name': spec.table, 'column_name': col})
    out.append({'table_name': 'notification_event', 'column_name': 'notification_event_id'})
    out.append({'table_name': 'notification_recipient', 'column_name': 'notification_event_id'})
    return out


def test_collect_issues_empty_on_complete_catalog():
    issues = collect_submit_probe_schema_issues(_catalog(_full_catalog_rows()))
    assert issues == []


def test_collect_issues_reports_missing_table():
    rows = [r for r in _full_catalog_rows() if r['table_name'] != 'version_additional_cost']
    issues = collect_submit_probe_schema_issues(_catalog(rows))
    assert any('version_additional_cost' in item for item in issues)
    assert not any('version_cost' in item and 'version_additional_cost' not in item for item in issues)


def test_collect_issues_reports_multiple_missing_columns():
    rows = _full_catalog_rows()
    rows = [r for r in rows if not (r['table_name'] == 'pricing_case' and r['column_name'] == 'created_by')]
    rows = [r for r in rows if r['table_name'] != 'approval_step']
    issues = collect_submit_probe_schema_issues(_catalog(rows))
    assert len(issues) >= 2
    assert any('pricing_case.created_by' in item for item in issues)
    assert any('approval_step' in item for item in issues)


def test_preflight_aborts_before_writes():
    with pytest.raises(_Abort) as exc:
        run_submit_probe_schema_preflight(_catalog([]), abort_class=_Abort)
    assert 'schema preflight failed' in str(exc.value).lower()
    assert exc.value.exit_code == 3


def test_baseline_sql_uses_version_additional_cost_not_version_cost():
    from price_track.diagnostics import approval_submit_rollback_probe as mod

    source = open(mod.__file__, encoding='utf-8').read()
    assert 'pt.version_additional_cost' in source
    assert 'pt.version_cost' not in source
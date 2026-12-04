"""Isolated read-only SQL probes for the submit-preview dependency chain."""
from __future__ import annotations

import time
from typing import Any, Callable
from uuid import UUID

from sqlalchemy import text

from price_track.diagnostics.approval_sql import active_database_name, session_transaction_state
from price_track.diagnostics.submit_preview_local import StageResult, _run_stage
from price_track.repositories.approval_writes import ApprovalWriteRepository
from price_track.repositories.governance import GovernanceRepository
from price_track.repositories.scenarios import ScenarioRepository
from price_track.repositories.versions import VersionRepository
from price_track.services.draft_saved_calculation import DraftSavedCalculationService
from price_track.services.scenarios import current_revision


def _with_fresh_session(factory, fn: Callable[[Any], Any]):
    with factory() as session:
        return fn(session)


def run_submit_preview_chain_diagnostics(
    *,
    case_id: UUID,
    draft_id: UUID,
    saved_revision: str | None,
    price_sessions_factory,
    project_sessions_factory,
    emit: Callable[[str], None] | None = None,
) -> list[StageResult]:
    """Stages that each use a managed session; failures do not poison later isolated probes."""
    out = emit or print
    results: list[StageResult] = []

    def record(stage: StageResult) -> None:
        results.append(stage)
        mark = 'PASS' if stage.ok else 'FAIL'
        out(f'[{mark}] {stage.name}')
        if stage.extra:
            for key, value in stage.extra.items():
                if key != 'skipped':
                    out(f'  {key}={value}')
        if not stage.ok:
            out(stage.detail)

    def isolated(name: str, fn, *, sql_hint: str | None = None) -> None:
        started = time.perf_counter()

        def wrapped():
            return _with_fresh_session(price_sessions_factory, fn)

        stage, _value = _run_stage(name, wrapped, sql_hint=sql_hint)
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        extra = dict(stage.extra or {})
        extra['elapsed_ms'] = elapsed_ms
        extra['database'] = extra.get('database')
        stage = StageResult(stage.name, stage.ok, stage.detail, extra)
        record(stage)

    isolated(
        'chain_provisional_contract_catalog',
        lambda s: VersionRepository(s).provisional_contract(),
        sql_hint='sys.tables/columns/indexes/triggers for pt pricing_version family',
    )
    isolated(
        'chain_approval_persist_contract_available',
        lambda s: ApprovalWriteRepository(s).contract_available(),
        sql_hint='VersionRepository.provisional_contract + OBJECT_ID pt.approval_* + TR_version_status_guard',
    )
    isolated(
        'chain_governance_effective_versions',
        lambda s: GovernanceRepository(s).effective_versions(),
        sql_hint='SELECT pt.governance_version active rows excluding placeholder 9001',
    )

    def bands_probe(session):
        gov = GovernanceRepository(session)
        rows = gov.effective_versions()
        if not rows:
            return []
        gid = rows[0]['governance_version_id']
        return gov.bands(gid)

    isolated(
        'chain_governance_band_catalog',
        bands_probe,
        sql_hint='COL_LENGTH gm_*_inclusive then SELECT pt.governance_band',
    )

    if saved_revision:
        isolated(
            'chain_draft_revision_saved_event_lookup',
            lambda s: DraftSavedCalculationService(s).resolve(
                case_id,
                draft_id,
                saved_revision=saved_revision,
                saved_at='2099-01-01',
            ),
            sql_hint='case_event JSON_VALUE saved_revision (ISJSON guarded)',
        )
    else:
        record(
            StageResult(
                'chain_draft_revision_saved_event_lookup',
                True,
                'SKIPPED: no saved_revision on working draft',
                {'skipped': True},
            ),
        )

    isolated(
        'chain_working_draft_readonly_state',
        lambda s: current_revision(
            ScenarioRepository(s).current_state(draft_id, for_update=False),
        ),
        sql_hint='ScenarioRepository.current_state(for_update=False)',
    )

    def project_database_name():
        with project_sessions_factory() as ps:
            row = ps.execute(text('SELECT DB_NAME() AS db_name')).mappings().first()
            return row['db_name'] if row else None

    stage, _payload = _run_stage(
        'chain_project_track_database_name',
        project_database_name,
        sql_hint='SELECT DB_NAME() on Project Track session',
    )
    started = time.perf_counter()
    stage = StageResult(
        stage.name,
        stage.ok,
        stage.detail,
        {**(stage.extra or {}), 'elapsed_ms': int((time.perf_counter() - started) * 1000)},
    )
    record(stage)

    with price_sessions_factory() as session:
        db = active_database_name(session)
        txn = session_transaction_state(session)
        record(
            StageResult(
                'chain_session_transaction_baseline',
                True,
                'ok',
                {'database': db, **txn},
            ),
        )

    return results
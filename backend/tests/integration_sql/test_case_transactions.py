"""Opt-in Step 6C SQL Server transaction tests for local synthetic data only.

WARNING: These tests perform real INSERT/DELETE operations in PriceTrack_Dev.
They never write to sandbox_project-track. Run only on an authorized, isolated
local development database, with a verified backup and no other writers.

Required opt-in: RUN_CASE_TRANSACTION_TESTS=1
"""

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import UUID

import pytest
from fastapi import HTTPException
from sqlalchemy import text

from price_track.config import get_settings
from price_track.db.connections import create_connections
from price_track.repositories.cases import CaseRepository
from price_track.repositories.opportunities import OpportunityReader
from price_track.schemas.cases import CreateCase
from price_track.security.dependencies import Principal
from price_track.services.cases import CaseService

pytestmark = pytest.mark.integration_sql

IDS = {
    "creation": "006PT5A00000000016",
    "concurrent": "006PT5A00000000017",
    "rollback": "006PT5A00000000018",
}

# All known FK children of pricing_case / working_draft from reviewed SSMS output.
CASE_CHILDREN = (
    ("case_assignment", "case_id"),
    ("case_event", "case_id"),
    ("hr_cost_request", "case_id"),
    ("notification_event", "case_id"),
    ("pricing_scenario", "case_id"),
    ("pricing_version", "case_id"),
)
DRAFT_CHILDREN = (
    ("draft_additional_cost", "draft_id"),
    ("draft_resource", "draft_id"),
    ("pricing_scenario", "draft_id"),
)


def _payload(opportunity_id):
    return CreateCase(
        opportunity_id=opportunity_id,
        currency_code="USD",
        hours_per_month=160,
        bench_loading_pct=0,
    )


def _cases(connection, opportunity_id):
    return connection.execute(
        text("SELECT case_id, created_by FROM pt.pricing_case WHERE opportunity_id=:id"),
        {"id": opportunity_id},
    ).mappings().all()


def _drafts(connection, case_id):
    return connection.execute(
        text("SELECT draft_id FROM pt.working_draft WHERE case_id=:id"),
        {"id": case_id},
    ).scalars().all()


def _assert_one_case_one_draft(connections, opportunity_id, created_by):
    with connections.price_engine.connect() as connection:
        rows = _cases(connection, opportunity_id)
        assert len(rows) == 1
        assert str(rows[0]["created_by"]).lower() == str(created_by).lower()
        drafts = _drafts(connection, rows[0]["case_id"])
        assert len(drafts) == 1
        return str(rows[0]["case_id"]), str(drafts[0])


def _preflight(connections, opportunity_id):
    settings = get_settings()
    assert settings.app_env == "development"
    assert settings.sql_server_host.lower() in ("localhost", "127.0.0.1", ".", "(local)")
    assert settings.price_track_database == "PriceTrack_Dev"
    assert settings.project_track_database == "sandbox_project-track"

    with connections.price_engine.connect() as connection:
        assert connection.scalar(text("SELECT DB_NAME()")) == "PriceTrack_Dev"
        assert not _cases(connection, opportunity_id), (
            f"Opportunity {opportunity_id} already has a case; refusing to modify it"
        )
    with connections.project_engine.connect() as connection:
        assert connection.scalar(text("SELECT DB_NAME()")) == "sandbox_project-track"
        count = connection.scalar(
            text("SELECT COUNT_BIG(*) FROM dbo.salesforce_opportunities WHERE [Opportunity ID]=:id"),
            {"id": opportunity_id},
        )
        assert count == 1, "Expected exactly one source opportunity"


def _check_no_children(connection, table, column, identifier):
    # Table/column names are hard-coded allowlisted identifiers, never user input.
    count = connection.scalar(
        text(f"SELECT COUNT_BIG(*) FROM pt.[{table}] WHERE [{column}]=:id"),
        {"id": identifier},
    )
    if count:
        raise RuntimeError(
            f"Cleanup blocked: pt.{table} has {count} dependent rows; manual review required"
        )


def _cleanup_owned_case(connections, opportunity_id, case_id, draft_id, user_id):
    """Delete only the exact case/draft created by this test; refuse surprises."""
    with connections.price_engine.begin() as connection:
        assert connection.scalar(text("SELECT DB_NAME()")) == "PriceTrack_Dev"
        rows = _cases(connection, opportunity_id)
        if len(rows) != 1 or str(rows[0]["case_id"]).lower() != case_id.lower():
            raise RuntimeError("Cleanup blocked: case identity mismatch")
        if str(rows[0]["created_by"]).lower() != str(user_id).lower():
            raise RuntimeError("Cleanup blocked: case creator mismatch")
        drafts = _drafts(connection, case_id)
        if len(drafts) != 1 or str(drafts[0]).lower() != draft_id.lower():
            raise RuntimeError("Cleanup blocked: draft identity mismatch")
        for table, column in CASE_CHILDREN:
            _check_no_children(connection, table, column, case_id)
        for table, column in DRAFT_CHILDREN:
            _check_no_children(connection, table, column, draft_id)
        draft_result = connection.execute(
            text("DELETE FROM pt.working_draft WHERE case_id=:case_id AND draft_id=:draft_id"),
            {"case_id": case_id, "draft_id": draft_id},
        )
        if draft_result.rowcount != 1:
            raise RuntimeError("Cleanup blocked: draft delete count mismatch")
        case_result = connection.execute(
            text("DELETE FROM pt.pricing_case WHERE case_id=:case_id AND opportunity_id=:opportunity_id AND created_by=:user_id"),
            {"case_id": case_id, "opportunity_id": opportunity_id, "user_id": str(user_id)},
        )
        if case_result.rowcount != 1:
            raise RuntimeError("Cleanup blocked: case delete count mismatch")
    with connections.price_engine.connect() as connection:
        assert not _cases(connection, opportunity_id)
        assert not _drafts(connection, case_id)


@pytest.fixture(scope="module")
def databases():
    if os.getenv("RUN_CASE_TRANSACTION_TESTS") != "1":
        pytest.skip("Live PriceTrack_Dev writes disabled; explicit opt-in required")
    connections = create_connections(get_settings())
    try:
        yield connections
    finally:
        connections.dispose()


@pytest.fixture(scope="module")
def active_user(databases):
    with databases.project_engine.connect() as connection:
        row = connection.execute(
            text("SELECT TOP (1) id FROM dbo.auth_users WHERE status='active' ORDER BY id")
        ).first()
    if row is None:
        pytest.fail("No active synthetic source user; tests cannot proceed")
    return Principal(UUID(str(row[0])), frozenset({"pricing:create"}))


def test_live_case_creation(databases, active_user):
    opportunity_id = IDS["creation"]
    _preflight(databases, opportunity_id)
    case_id = None
    draft_id = None
    try:
        source = OpportunityReader(databases.project_sessions)
        with databases.price_sessions() as session:
            result = CaseService(session, source).create(_payload(opportunity_id), active_user)
            case_id = str(result["case_id"])
        verified_case_id, draft_id = _assert_one_case_one_draft(
            databases, opportunity_id, active_user.user_id
        )
        assert case_id.lower() == verified_case_id.lower()
    finally:
        # Recover exact identity only when a committed case belongs to the test user.
        with databases.price_engine.connect() as connection:
            rows = _cases(connection, opportunity_id)
            if len(rows) == 1 and str(rows[0]["created_by"]).lower() == str(active_user.user_id).lower():
                actual_case_id = str(rows[0]["case_id"])
                actual_drafts = _drafts(connection, actual_case_id)
                if len(actual_drafts) == 1 and (case_id is None or actual_case_id.lower() == case_id.lower()):
                    case_id, draft_id = actual_case_id, str(actual_drafts[0])
        if case_id and draft_id:
            _cleanup_owned_case(databases, opportunity_id, case_id, draft_id, active_user.user_id)
        elif rows:
            raise RuntimeError("Test left an unverified case; manual cleanup review required")


def test_concurrent_duplicate_requests(databases, active_user):
    opportunity_id = IDS["concurrent"]
    _preflight(databases, opportunity_id)
    barrier = Barrier(2)
    results = []
    try:
        def worker():
            source = OpportunityReader(databases.project_sessions)
            with databases.price_sessions() as session:
                barrier.wait(timeout=15)
                try:
                    result = CaseService(session, source).create(_payload(opportunity_id), active_user)
                    return ("created", str(result["case_id"]))
                except HTTPException as exc:
                    return ("rejected", exc.status_code)

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(worker) for _ in range(2)]
            # Always collect both outcomes; unexpected exceptions fail the test.
            results = [future.result(timeout=45) for future in futures]
        assert sum(result[0] == "created" for result in results) == 1, results
        assert sum(result == ("rejected", 409) for result in results) == 1, results
        _assert_one_case_one_draft(databases, opportunity_id, active_user.user_id)
    finally:
        with databases.price_engine.connect() as connection:
            rows = _cases(connection, opportunity_id)
            if len(rows) == 1 and str(rows[0]["created_by"]).lower() == str(active_user.user_id).lower():
                case_id = str(rows[0]["case_id"])
                drafts = _drafts(connection, case_id)
            else:
                case_id, drafts = None, []
        if case_id and len(drafts) == 1:
            _cleanup_owned_case(databases, opportunity_id, case_id, str(drafts[0]), active_user.user_id)
        elif rows:
            raise RuntimeError("Concurrency test left an unverified case; manual cleanup review required")


def test_transaction_rollback(databases, active_user, monkeypatch):
    opportunity_id = IDS["rollback"]
    _preflight(databases, opportunity_id)
    source = OpportunityReader(databases.project_sessions)

    def fail_draft(self, values):
        raise RuntimeError("Injected draft insertion failure")

    with monkeypatch.context() as patch:
        patch.setattr(CaseRepository, "insert_draft", fail_draft)
        with databases.price_sessions() as session:
            with pytest.raises(RuntimeError, match="Injected draft insertion failure"):
                CaseService(session, source).create(_payload(opportunity_id), active_user)
    with databases.price_engine.connect() as connection:
        assert not _cases(connection, opportunity_id), "Failed transaction left a Pricing Case"

"""SQLAlchemy transaction ownership for price_transaction (submit-preview safe)."""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from price_track.db.transactions import price_transaction


@pytest.fixture()
def sqlite_session():
    engine = create_engine('sqlite+pysqlite:///:memory:')
    try:
        with Session(engine) as session:
            yield session
    finally:
        engine.dispose()


def test_price_transaction_begins_when_idle(sqlite_session: Session):
    assert not sqlite_session.in_transaction()
    with price_transaction(sqlite_session):
        assert sqlite_session.in_transaction()
        sqlite_session.execute(text('SELECT 1'))
    assert not sqlite_session.in_transaction()


def test_price_transaction_joins_after_autobegin(sqlite_session: Session):
    sqlite_session.execute(text('SELECT 1'))
    assert sqlite_session.in_transaction()
    with price_transaction(sqlite_session):
        sqlite_session.execute(text('SELECT 2'))
    assert not sqlite_session.in_transaction()


def test_nested_price_transaction_does_not_raise(sqlite_session: Session):
    with price_transaction(sqlite_session):
        with price_transaction(sqlite_session):
            sqlite_session.execute(text('SELECT 1'))


def test_nested_join_commits_once_on_outer_exit(sqlite_session: Session):
    sqlite_session.execute(text('CREATE TABLE IF NOT EXISTS nested_tx (id INTEGER)'))
    with price_transaction(sqlite_session):
        sqlite_session.execute(text('INSERT INTO nested_tx VALUES (1)'))
        with price_transaction(sqlite_session):
            sqlite_session.execute(text('INSERT INTO nested_tx VALUES (2)'))
    assert sqlite_session.scalar(text('SELECT COUNT(*) FROM nested_tx')) == 2


def test_submit_preview_dependency_probe_pattern(sqlite_session: Session):
    """Mimics approvals.service contract probe then submit_preview price_transaction."""
    sqlite_session.execute(text('SELECT CASE WHEN 1=1 THEN 1 ELSE 0 END'))
    assert sqlite_session.in_transaction()
    with price_transaction(sqlite_session):
        sqlite_session.execute(text('SELECT 2'))


def test_rollback_on_failure_still_outer(sqlite_session: Session):
    with pytest.raises(RuntimeError):
        with price_transaction(sqlite_session):
            sqlite_session.execute(text('SELECT 1'))
            raise RuntimeError('abort')
    assert not sqlite_session.in_transaction()
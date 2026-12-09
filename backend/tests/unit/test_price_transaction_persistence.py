"""Persistence and commit ownership for re-entrant price_transaction."""
from __future__ import annotations

from contextlib import contextmanager

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from price_track.db.transactions import price_transaction


@pytest.fixture()
def engine():
    eng = create_engine('sqlite+pysqlite:///:memory:')
    with eng.begin() as conn:
        conn.execute(text('CREATE TABLE ledger (id INTEGER PRIMARY KEY, note TEXT)'))
        conn.execute(text("INSERT INTO ledger (id, note) VALUES (0, 'seed')"))
    try:
        yield eng
    finally:
        eng.dispose()


def _count(engine) -> int:
    with Session(engine) as session:
        return int(session.scalar(text('SELECT COUNT(*) FROM ledger')))


def test_explicit_price_transaction_commits_before_session_close(engine):
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        with price_transaction(session):
            session.execute(text("INSERT INTO ledger (note) VALUES ('explicit-boundary')"))
    assert _count(engine) == 2


def test_autobegin_join_commits_on_session_context_exit(engine):
    """Request-scoped pattern: probe SELECT autobegins, service joins, writes, session __exit__ commits."""
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    @contextmanager
    def request_price_session():
        with factory() as session:
            yield session

    with request_price_session() as session:
        session.execute(text('SELECT 1'))  # autobegin / contract probe
        with price_transaction(session):
            session.execute(text("INSERT INTO ledger (note) VALUES ('joined-autobegin')"))
    assert _count(engine) == 2


def test_second_session_sees_committed_write(engine):
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        with price_transaction(session):
            session.execute(text("INSERT INTO ledger (note) VALUES ('cross-session')"))
    with Session(engine) as reader:
        row = reader.execute(text("SELECT note FROM ledger WHERE note='cross-session'")).first()
        assert row is not None


def test_failed_outer_price_transaction_rolls_back(engine):
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with pytest.raises(RuntimeError):
        with factory() as session:
            with price_transaction(session):
                session.execute(text("INSERT INTO ledger (note) VALUES ('should-roll-back')"))
                raise RuntimeError('fail submit')
    with Session(engine) as reader:
        assert reader.execute(text("SELECT COUNT(*) FROM ledger")).scalar() == 1


def test_submit_preview_read_only_join_does_not_insert(engine):
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    before = _count(engine)

    @contextmanager
    def request_price_session():
        with factory() as session:
            yield session

    with request_price_session() as session:
        session.execute(text('SELECT COUNT(*) FROM ledger'))
        with price_transaction(session):
            session.execute(text('SELECT note FROM ledger'))
    assert _count(engine) == before
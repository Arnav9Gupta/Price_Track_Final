from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy.orm import Session

_PRICE_TX_DEPTH = 'price_tx_depth'


def _sqlalchemy_in_transaction(session: Session) -> bool:
    """True when the ORM already has an active transaction (including autobegin)."""
    probe = getattr(session, 'in_transaction', None)
    if callable(probe):
        return bool(probe())
    legacy = getattr(session, 'transaction', None)
    if legacy is not None:
        is_active = getattr(legacy, 'is_active', None)
        if is_active is not None:
            return bool(is_active)
        return True
    return False


def session_in_transaction(session: Session) -> bool:
    """Public helper: SQLAlchemy-active or nested inside price_transaction."""
    depth = int(_session_info(session).get(_PRICE_TX_DEPTH, 0))
    return _sqlalchemy_in_transaction(session) or depth > 0


def _session_info(session: Session) -> dict[str, Any]:
    info = getattr(session, 'info', None)
    if isinstance(info, dict):
        return info
    bag = getattr(session, '_price_tx_info', None)
    if isinstance(bag, dict):
        return bag
    bag = {}
    try:
        session._price_tx_info = bag  # type: ignore[attr-defined]
    except Exception:
        return {}
    return bag


@contextmanager
def price_transaction(session: Session) -> Iterator[Session]:
    """
    Outermost price_transaction commits; nested calls join without intermediate commit.

    - Idle session: session.begin() owns commit/rollback.
    - Autobegin before the boundary: outermost block commits/rolls back explicitly.
    - Nested price_transaction (depth > 0): no intermediate commit.
    """
    info = _session_info(session)
    depth = int(info.get(_PRICE_TX_DEPTH, 0))
    join_existing = _sqlalchemy_in_transaction(session) or depth > 0
    info[_PRICE_TX_DEPTH] = depth + 1
    try:
        if join_existing:
            try:
                yield session
            except BaseException:
                if depth == 0 and hasattr(session, 'rollback'):
                    session.rollback()
                raise
            else:
                if depth == 0 and hasattr(session, 'commit'):
                    session.commit()
        else:
            with session.begin():
                yield session
    finally:
        info[_PRICE_TX_DEPTH] = depth
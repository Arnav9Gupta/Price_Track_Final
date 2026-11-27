from collections.abc import Iterator
from contextlib import contextmanager
from sqlalchemy.orm import Session


@contextmanager
def price_transaction(session: Session) -> Iterator[Session]:
    """Services own commits; repositories receive an existing session only."""
    with session.begin():
        yield session

from collections.abc import Iterator
from fastapi import Request
from sqlalchemy.orm import Session


def price_session(request: Request) -> Iterator[Session]:
    with request.app.state.databases.price_sessions() as session:
        yield session


def project_session(request: Request) -> Iterator[Session]:
    with request.app.state.databases.project_sessions() as session:
        yield session

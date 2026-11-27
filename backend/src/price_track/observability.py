import logging
import uuid
from fastapi import Request


def configure_logging(level: str) -> None:
    logging.basicConfig(level=level, format='%(asctime)s %(levelname)s %(name)s %(message)s')
    logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)


async def correlation_id(request: Request, call_next):
    request.state.request_id = str(uuid.uuid4())
    response = await call_next(request)
    response.headers['X-Request-ID'] = request.state.request_id
    return response

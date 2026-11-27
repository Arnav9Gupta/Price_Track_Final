"""Responses never disclose ODBC messages, connection strings or SQL text."""
from fastapi import Request
from fastapi.responses import JSONResponse


async def unhandled_error(_request: Request, _error: Exception) -> JSONResponse:
    return JSONResponse({'detail': 'Internal server error'}, status_code=500)

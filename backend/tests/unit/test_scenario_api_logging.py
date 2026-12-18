"""Scenario API logs SQL failures without exposing details to clients."""
import logging
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

from price_track.api.v1 import scenarios as scenario_api


def test_run_logs_sqlalchemy_and_returns_generic_503(caplog):
    class _BrokenSession:
        def execute(self, *args, **kwargs):
            raise RuntimeError('no db')

    session = _BrokenSession()

    def boom(_case_id):
        raise SQLAlchemyError('simulated failure', None, Exception('8152 String or binary data would be truncated'))

    caplog.set_level(logging.ERROR, logger='price_track.api.scenarios')
    case_id = uuid4()
    with pytest.raises(HTTPException) as exc:
        scenario_api.run(
            boom,
            case_id,
            session=session,
            case_id=case_id,
            request_id='corr-test-1',
        )
    assert exc.value.status_code == 503
    assert exc.value.detail == 'Scenario database unavailable'
    assert any('Failed scenario operation' in rec.message for rec in caplog.records)
    assert any('workspace_sql_failure' in rec.message for rec in caplog.records)
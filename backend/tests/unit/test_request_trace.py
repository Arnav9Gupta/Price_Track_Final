"""Development request trace helper."""
import json

from price_track.diagnostics import request_trace


def test_trace_event_writes_ndjson(tmp_path, monkeypatch):
    path = tmp_path / 'debug-59d6e5.log'
    monkeypatch.setattr(request_trace, 'DEBUG_LOG_PATH', str(path))
    monkeypatch.delenv('PT_DEBUG_TRACE', raising=False)
    request_trace.trace_event(
        event='unit_test',
        request_id='rid-1',
        app_env='development',
        hypothesis_id='E',
        path='/pricing-cases/x/approvals/submit-preview',
    )
    lines = path.read_text(encoding='utf-8').strip().splitlines()
    assert len(lines) == 1
    payload = json.loads(lines[0])
    assert payload['sessionId'] == '59d6e5'
    assert payload['message'] == 'unit_test'
    assert payload['data']['request_id'] == 'rid-1'
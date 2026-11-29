"""Development auth same-origin checks (Live Mode Vite proxy contract)."""
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from starlette.datastructures import URL

from price_track.security.local_auth import _same_origin


def test_same_origin_blocks_browser_to_backend_direct():
    """Direct cross-host calls (no Vite proxy) must stay blocked."""
    request = SimpleNamespace(
        headers={'origin': 'http://localhost:5173'},
        base_url=URL('http://127.0.0.1:8000/'),
    )
    with pytest.raises(HTTPException) as err:
        _same_origin(request)
    assert err.value.status_code == 403
    assert 'Cross-origin' in err.value.detail


def test_same_origin_allows_proxied_live_dev():
    """Proxied Live Mode: Host and Origin both reflect the Vite dev server."""
    request = SimpleNamespace(
        headers={'origin': 'http://localhost:5173'},
        base_url=URL('http://localhost:5173/'),
    )
    _same_origin(request)


def test_same_origin_allows_missing_origin():
    request = SimpleNamespace(headers={}, base_url=URL('http://127.0.0.1:8000/'))
    _same_origin(request)
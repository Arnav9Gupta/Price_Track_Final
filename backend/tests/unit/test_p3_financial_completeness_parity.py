"""SQL fn_provisional_snapshot_incomplete parity vs Python fallback (source semantics, no SQL Server)."""
from __future__ import annotations

import json

from price_track.services.version_abandon import provisional_snapshot_incomplete_python

FIXTURES: list[tuple[str, str | None, str | None, bool]] = [
    ('complete_zero_totals', '{"provisional_total_revenue":"0","provisional_total_cost":"0"}', '[]', False),
    ('missing_preview_json', None, '[]', True),
    ('malformed_preview_json', '{not-json', '[]', True),
    (
        'malformed_blockers_json',
        '{"provisional_total_revenue":"1","provisional_total_cost":"1"}',
        '{bad',
        False,
    ),
    ('nonempty_blockers_json', '{"status":"ok"}', '["blocked_calc"]', True),
    ('legacy_blocked_status', '{"status":"blocked","preview_available":false}', '[]', True),
    ('ambiguous_unknown_shape', '{"unknown_field":true}', '[]', False),
    (
        'complete_nonzero_totals',
        '{"provisional_total_revenue":"100","provisional_total_cost":"80"}',
        '[]',
        False,
    ),
]


def _sql_fn_reference(raw_preview: str | None, raw_blockers: str | None) -> bool:
    """Reference port of pt.fn_provisional_snapshot_incomplete from step6g_p3 apply script."""
    if raw_blockers is not None:
        try:
            parsed = json.loads(raw_blockers)
        except json.JSONDecodeError:
            return False
        if isinstance(parsed, list) and any(str(v).strip() for v in parsed if v):
            return True

    if not raw_preview:
        return True
    try:
        parsed_p = json.loads(raw_preview)
    except json.JSONDecodeError:
        return True
    if not isinstance(parsed_p, dict):
        return True

    if str(parsed_p.get('status') or '').lower() == 'blocked':
        return True
    if str(parsed_p.get('preview_available') or '').lower() == 'false':
        return True

    for side in (parsed_p, parsed_p.get('financial_preview') if isinstance(parsed_p.get('financial_preview'), dict) else {}):
        if not isinstance(side, dict):
            continue
        blockers = side.get('blockers')
        if isinstance(blockers, list) and any(str(v).strip() for v in blockers if v):
            return True

    rev = (
        parsed_p.get('provisional_total_revenue')
        or parsed_p.get('total_revenue')
        or (parsed_p.get('financial_preview') or {}).get('provisional_total_revenue')
        or (parsed_p.get('financial_preview') or {}).get('total_revenue')
    )
    cost = (
        parsed_p.get('provisional_total_cost')
        or parsed_p.get('total_cost')
        or (parsed_p.get('financial_preview') or {}).get('provisional_total_cost')
        or (parsed_p.get('financial_preview') or {}).get('total_cost')
    )

    def decimalish(value: object) -> bool:
        if value is None:
            return False
        try:
            float(str(value))
            return True
        except ValueError:
            return False

    if decimalish(rev) and decimalish(cost):
        return False

    if any(
        parsed_p.get(key) is not None
        for key in (
            'provisional_total_revenue',
            'total_revenue',
            'financial_preview',
            'regions',
            'provisional_regions',
        )
    ):
        return True
    return False


def test_python_fallback_matches_sql_reference_fixtures():
    for name, preview, blockers, expected_incomplete in FIXTURES:
        py = provisional_snapshot_incomplete_python(preview, blockers)
        sql_ref = _sql_fn_reference(preview, blockers)
        assert py == expected_incomplete, f'{name}: python expected {expected_incomplete}'
        assert sql_ref == expected_incomplete, f'{name}: sql ref expected {expected_incomplete}'
        assert py == sql_ref, f'{name}: python/sql mismatch'
"""Normalize durable Saved Calculation previews for approval and UI readiness."""
from __future__ import annotations

from decimal import Decimal
from typing import Any


def _decimalish(value: Any) -> bool:
    if value is None or value == '':
        return False
    try:
        Decimal(str(value))
        return True
    except Exception:
        return False


def normalize_financial_snapshot_dict(raw: dict | None) -> dict | None:
    """Align FinancialPreview / version_provisional_result JSON for approval consumers."""
    if not raw or not isinstance(raw, dict):
        return None
    out: dict[str, Any] = dict(raw)
    nested = out.get('financial_preview')
    if isinstance(nested, dict):
        out = dict(nested)

    prov = out.get('provisional_regions')
    if not isinstance(prov, dict) or not prov:
        regions = out.get('regions')
        if isinstance(regions, dict) and regions:
            prov = {}
            for side, bucket in regions.items():
                if not isinstance(bucket, dict):
                    continue
                prov[str(side)] = {
                    'resource_cost': bucket.get('resource_cost'),
                    'revenue': bucket.get('revenue'),
                }
            if prov:
                out['provisional_regions'] = prov

    if out.get('provisional_total_revenue') is None and _decimalish(out.get('total_revenue')):
        out['provisional_total_revenue'] = out['total_revenue']
    if out.get('provisional_total_cost') is None and _decimalish(out.get('total_cost')):
        out['provisional_total_cost'] = out['total_cost']
    if out.get('provisional_overall_cm_pct') is None and _decimalish(out.get('cm_pct')):
        out['provisional_overall_cm_pct'] = out['cm_pct']
    if out.get('actual_overall_gm_pct') is None and _decimalish(out.get('projected_gm_pct')):
        out['actual_overall_gm_pct'] = out['projected_gm_pct']

    if not _decimalish(out.get('provisional_total_revenue')):
        return None
    return out


REQUIRED_APPROVAL_FIELDS = (
    'provisional_total_revenue',
    'provisional_total_cost',
)


def missing_financial_fields(normalized: dict | None) -> list[str]:
    if not normalized:
        return list(REQUIRED_APPROVAL_FIELDS)
    missing: list[str] = []
    for key in REQUIRED_APPROVAL_FIELDS:
        if not _decimalish(normalized.get(key)):
            missing.append(key)
    return missing


def _collect_preview_blockers(raw: dict | None) -> list[str]:
    if not raw or not isinstance(raw, dict):
        return []
    nested = raw.get('financial_preview')
    sources = [raw]
    if isinstance(nested, dict):
        sources.append(nested)
    blockers: list[str] = []
    for item in sources:
        values = item.get('blockers')
        if isinstance(values, list):
            blockers.extend(str(v) for v in values if v)
    return list(dict.fromkeys(blockers))


def financial_snapshot_readiness(raw: dict | None) -> tuple[dict | None, list[str]]:
    """Return normalized snapshot and human-readable blockers (empty if ready)."""
    preview_blockers = _collect_preview_blockers(raw)
    normalized = normalize_financial_snapshot_dict(raw)
    if normalized is None:
        if preview_blockers:
            return None, preview_blockers
        return None, ['Financial snapshot unavailable for the saved draft revision']
    missing = missing_financial_fields(normalized)
    if missing:
        if preview_blockers:
            return None, preview_blockers
        return None, [
            'Saved Calculation financial snapshot is incomplete '
            f'(missing: {", ".join(missing)})',
        ]
    return normalized, []


def financial_snapshot_available(raw: dict | None) -> bool:
    normalized, blockers = financial_snapshot_readiness(raw)
    return normalized is not None and not blockers


def _fin07_stale_blocker_message(blocker: str) -> bool:
    text = str(blocker)
    if not text.startswith('FIN-07'):
        return False
    return any(
        token in text
        for token in (
            'Vertical GM Master',
            'no Vertical GM Master row',
            'actual GM requires',
            'actual GM unavailable',
        )
    )


def approval_submission_snapshot_readiness(
    raw: dict | None,
) -> tuple[dict | None, list[str]]:
    """
    Pricing approval readiness: revenue/cost totals and Actual Overall GM.

    Ignores quote_blockers and stale FIN-07 entries on saved previews when
    actual_overall_gm_pct is already present (official quote may remain blocked).
    """
    normalized, blockers = financial_snapshot_readiness(raw)
    if normalized is None:
        return None, blockers
    if _decimalish(normalized.get('actual_overall_gm_pct')):
        blockers = [b for b in blockers if not _fin07_stale_blocker_message(b)]
    quote_only = [b for b in (normalized.get('quote_blockers') or []) if b]
    blockers = [b for b in blockers if b not in quote_only]
    if not _decimalish(normalized.get('actual_overall_gm_pct')):
        if not any('FIN-07' in b for b in blockers):
            blockers.append(
                'Achieved overall GM is unavailable (FIN-07). Governance routing requires '
                'actual_overall_gm_pct from the saved financial snapshot; zero or CM '
                'must not be substituted.',
            )
    return normalized, blockers
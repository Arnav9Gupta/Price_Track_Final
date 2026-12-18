"""Snapshot resource effective-rate validation for scenario capture."""
from __future__ import annotations

from fastapi import HTTPException


def scenario_resource_label(row: dict) -> str:
    side = row.get('delivery_side') or '—'
    cat = row.get('category_snapshot') or '—'
    role = row.get('role_ref') or '—'
    exp = row.get('experience_snapshot') or '—'
    return f'{side} — {cat} {role} ({exp})'


def missing_rate_message(row: dict) -> str:
    return f'{scenario_resource_label(row)}: Cost $/hr and Price $/hr are required.'


def validate_snapshot_resources_have_rates(resources: list[dict]) -> None:
    for row in resources:
        if row.get('effective_cost_rate') is None or row.get('effective_price_rate') is None:
            raise HTTPException(422, missing_rate_message(row))


def humanize_missing_rate_blocker(message: str, rows: list[dict]) -> str:
    prefix = 'Missing effective rates for resource '
    if not message.startswith(prefix):
        return message
    resource_id = message[len(prefix) :].strip()
    for row in rows:
        keys = (
            str(row.get('draft_resource_id') or ''),
            str(row.get('scenario_resource_id') or ''),
        )
        if resource_id in keys:
            return missing_rate_message(row)
    return message


def humanize_preview_blockers(blockers: list[str], rows: list[dict]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for line in blockers or []:
        text = humanize_missing_rate_blocker(line, rows)
        if text in seen:
            continue
        seen.add(text)
        out.append(text)
    return out


def financial_snapshot_commit_blockers(blockers: list[str]) -> str | None:
    for line in blockers or []:
        if 'Missing effective rates' in line:
            return line
        if 'Cost $/hr and Price $/hr are required' in line:
            return line
        if 'Invalid financial rate or coverage input' in line:
            return line
        if 'Missing approved USD rate/FX' in line:
            return line
    return None
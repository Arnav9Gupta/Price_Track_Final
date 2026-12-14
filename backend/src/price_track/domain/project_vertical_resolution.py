"""Authoritative project vertical for Vertical GM Master (FIN-07 / FIN-15).

Project vertical drives normalized GM ratios. It must not be confused with
Salesforce sub-vertical display labels unless an explicit master match exists.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

_PLACEHOLDER_DRAFT_VERTICAL = re.compile(r'provisional\s+sandbox', re.IGNORECASE)


def is_placeholder_draft_vertical(value: str | None) -> bool:
    if not value or not str(value).strip():
        return True
    return bool(_PLACEHOLDER_DRAFT_VERTICAL.search(str(value).strip()))


def fin07_missing_vertical_blocker() -> str:
    return (
        'FIN-07: project vertical is not configured for Vertical GM Master lookup '
        '(working_draft.vertical is missing or a provisional sandbox placeholder)'
    )


def fin07_missing_master_blocker(project_vertical: str) -> str:
    return f"FIN-07: no Vertical GM Master row for project vertical {project_vertical!r}"


def resolve_project_vertical(
    *,
    draft_vertical: str | None,
    salesforce_sub_vertical: str | None,
    resolve_master: Callable[[str | None], dict | Any | None],
) -> tuple[str | None, str | None]:
    """Return (project_vertical_key, source_label) without fabricating mappings."""

    draft_key = str(draft_vertical).strip() if draft_vertical else None
    if draft_key and not is_placeholder_draft_vertical(draft_key):
        if resolve_master(draft_key):
            return draft_key, 'working_draft.vertical'

    sf_key = str(salesforce_sub_vertical).strip() if salesforce_sub_vertical else None
    if sf_key and resolve_master(sf_key):
        return sf_key, 'salesforce.sub_vertical'

    if draft_key and not is_placeholder_draft_vertical(draft_key):
        return draft_key, 'working_draft.vertical_unmatched'

    if sf_key:
        return sf_key, 'salesforce.sub_vertical_unmatched'

    return None, None
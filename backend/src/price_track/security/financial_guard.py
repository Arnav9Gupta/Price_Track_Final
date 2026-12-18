"""Server-side financial visibility and cost-field redaction."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from fastapi import HTTPException

from price_track.repositories.financial_access import FinancialAccessRepository

COST_FIELD_KEYS = frozenset(
    {
        'effective_cost_rate',
        'original_cost_rate',
        'unit_cost',
        'committed_unit_cost',
        'committed_total_cost',
        'cost_per_hour',
        'provisional_total_cost',
        'onshore_cost',
        'offshore_cost',
        'bench_cost',
    }
)


class FinancialGuard:
    def __init__(self, session, principal):
        self.fin = FinancialAccessRepository(session)
        self.principal = principal

    def can_view_costs(self) -> bool:
        return self.fin.user_can_view_costs(
            self.principal.user_id,
            email=self.principal.email,
        )

    def require_view_costs(self) -> None:
        if not self.can_view_costs():
            raise HTTPException(403, 'Financial permission required to view cost data')

    def require_view_costs_for_write(self) -> None:
        """Committed costs and master rate writes."""
        self.require_view_costs()

    @staticmethod
    def redact_resource_row(row: dict[str, Any]) -> dict[str, Any]:
        out = dict(row)
        for key in ('effective_cost_rate', 'original_cost_rate'):
            if key in out:
                out[key] = None
        if out.get('rate_source_ref') and 'cost' in str(out.get('rate_source_ref', '')).lower():
            pass
        return out

    @staticmethod
    def redact_additional_cost_row(row: dict[str, Any]) -> dict[str, Any]:
        out = dict(row)
        for key in ('unit_cost', 'committed_unit_cost', 'committed_total_cost'):
            if key in out:
                out[key] = None
        return out

    @staticmethod
    def redact_financial_preview(preview: dict[str, Any] | None) -> dict[str, Any] | None:
        if preview is None:
            return None
        out = deepcopy(preview)
        for key in list(out.keys()):
            low = key.lower()
            if low in ('status', 'lines', 'regions', 'warnings'):
                continue
            if any(token in low for token in ('cost', 'revenue', 'cm', 'gm', 'margin')):
                out[key] = None
        lines = out.get('lines')
        if isinstance(lines, list):
            for line in lines:
                if isinstance(line, dict):
                    for lk in list(line.keys()):
                        if 'cost' in lk.lower():
                            line[lk] = None
        by_side = out.get('by_delivery_side')
        if isinstance(by_side, dict):
            for side in by_side.values():
                if isinstance(side, dict):
                    for sk in list(side.keys()):
                        if 'cost' in sk.lower():
                            side[sk] = None
        blockers = out.get('blockers')
        if not isinstance(blockers, list):
            blockers = []
        if 'Financial permission required' not in blockers:
            blockers = [*blockers, 'Financial permission required']
        out['blockers'] = blockers
        return out

    def apply_resource_rows(self, rows: list[dict]) -> list[dict]:
        if self.can_view_costs():
            return rows
        return [self.redact_resource_row(r) for r in rows]

    @staticmethod
    def redact_stored_result(row: dict[str, Any] | None) -> dict[str, Any]:
        if not row:
            return {}
        out = dict(row)
        for key in list(out.keys()):
            low = key.lower()
            if any(token in low for token in ('cost', 'cm', 'gm', 'margin')) and 'revenue' not in low:
                out[key] = None
        return out

    def apply_scenario_detail(self, detail: dict) -> dict:
        if self.can_view_costs():
            return detail
        out = deepcopy(detail)
        out['financial_preview'] = self.redact_financial_preview(out.get('financial_preview'))
        stored = out.get('stored_result')
        if isinstance(stored, dict):
            out['stored_result'] = self.redact_stored_result(stored)
        resources = out.get('resources')
        if isinstance(resources, list):
            out['resources'] = [self.redact_resource_row(r) for r in resources]
        costs = out.get('additional_costs')
        if isinstance(costs, list):
            out['additional_costs'] = [self.redact_additional_cost_row(c) for c in costs]
        blockers = out.get('financial_blockers')
        if not isinstance(blockers, list):
            blockers = []
        if 'Financial permission required' not in blockers:
            out['financial_blockers'] = [*blockers, 'Financial permission required']
        return out
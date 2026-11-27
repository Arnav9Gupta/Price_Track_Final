"""Fail-closed, explicit financial policy approval boundary.

Approval to use a workbook is not approval of a pricing choice. This module
records decisions supplied by a caller, but never supplies a default choice.
It performs no database access and does not enable quote calculations.
"""
from dataclasses import dataclass
from typing import Mapping

REQUIRED_QUOTE_DECISIONS = (
    'FIN-01', 'FIN-02', 'FIN-03', 'FIN-04', 'FIN-05',
    'FIN-10', 'FIN-11', 'FIN-12', 'FIN-18',
)
PROJECTED_GM_DECISIONS = ('FIN-07', 'FIN-08', 'FIN-15')
FIXED_OVERHEAD_DECISIONS = ('FIN-06',)


@dataclass(frozen=True)
class ApprovedDecision:
    decision_id: str
    selected_rule: str
    approver: str
    approval_date: str
    effective_version: str
    evidence_reference: str
    expected_example: str

    def is_documented(self) -> bool:
        return all(isinstance(value, str) and bool(value.strip()) for value in (
            self.selected_rule, self.approver, self.approval_date,
            self.effective_version, self.evidence_reference, self.expected_example,
        ))


def missing_decisions(
    decisions: Mapping[str, ApprovedDecision],
    *, include_projected_gm: bool = False,
    include_fixed_overhead: bool = False,
) -> tuple[str, ...]:
    """Return missing/incomplete decisions; never infer an approved choice."""
    required = list(REQUIRED_QUOTE_DECISIONS)
    if include_projected_gm:
        required.extend(PROJECTED_GM_DECISIONS)
    if include_fixed_overhead:
        required.extend(FIXED_OVERHEAD_DECISIONS)
    return tuple(
        key for key in required
        if key not in decisions
        or not isinstance(decisions[key], ApprovedDecision)
        or decisions[key].decision_id != key
        or not decisions[key].is_documented()
    )


def quote_policy_readiness(decisions: Mapping[str, ApprovedDecision]) -> dict[str, object]:
    """Documentation gate only; does not certify schema or implementation."""
    missing = missing_decisions(decisions)
    return {'decision_records_complete': not missing, 'missing_decisions': list(missing),
            'quote_calculation_enabled': False}

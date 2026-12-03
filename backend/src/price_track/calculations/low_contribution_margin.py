"""Overall contribution margin escalation threshold (informational; not a submission blocker)."""
from decimal import Decimal

from price_track.calculations.workbook import require_decimal

LOW_OVERALL_CM_THRESHOLD = Decimal('0.10')

LOW_OVERALL_CM_WARNING = (
    'Overall Contribution Margin is at or below 10%. '
    'The EVP will be notified if this pricing draft is submitted for approval.'
)

LOW_OVERALL_CM_NOTIFICATION_TITLE = 'Low Contribution Margin — Pricing Submission'


def format_notification_warning_context() -> str:
    return LOW_OVERALL_CM_WARNING


def overall_cm_below_warning_threshold(overall_cm_pct: Decimal | None) -> bool:
    if overall_cm_pct is None:
        return False
    require_decimal(overall_cm_pct)
    return overall_cm_pct <= LOW_OVERALL_CM_THRESHOLD
"""Submit preview must not reference missing pt.pricing_case.case_display_id."""
from types import SimpleNamespace
from uuid import uuid4
from unittest.mock import MagicMock

from price_track.services.approval_submission import ApprovalSubmissionService


def test_case_header_row_omits_display_id_when_column_absent():
    executed: list[str] = []

    class Session:
        def scalar(self, sql):
            return 0

        def execute(self, sql, params=None):
            executed.append(sql.text)
            return SimpleNamespace(mappings=lambda: SimpleNamespace(first=lambda: {'opportunity_id': '006', 'proposal_number': 'P1'}))

    svc = ApprovalSubmissionService(Session(), SimpleNamespace(user_id=uuid4()))
    row = svc._case_header_row(uuid4())
    assert row['proposal_number'] == 'P1'
    assert 'case_display_id' not in executed[0]
    assert executed[0].count('case_display_id') == 0


def test_case_header_row_selects_display_id_when_column_present():
    executed: list[str] = []

    class Session:
        def scalar(self, sql):
            return 1

        def execute(self, sql, params=None):
            executed.append(sql.text)
            return SimpleNamespace(
                mappings=lambda: SimpleNamespace(
                    first=lambda: {
                        'opportunity_id': '006',
                        'proposal_number': 'P1',
                        'case_display_id': 'PT-0099',
                    },
                ),
            )

    svc = ApprovalSubmissionService(Session(), SimpleNamespace(user_id=uuid4()))
    row = svc._case_header_row(uuid4())
    assert row['case_display_id'] == 'PT-0099'
    assert 'case_display_id' in executed[0]
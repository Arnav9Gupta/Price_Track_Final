"""Logical working version resolution for rework/resubmit."""
from uuid import uuid4

from price_track.services.working_draft_active_version import resolve_active_working_version_number


class _Maps(dict):
    def mappings(self):
        return self

    def first(self):
        return self.get('first')

    def scalar(self):
        return self.get('scalar')


class _Session:
    def __init__(self, *, logical: int | None = 14, captured_n: int = 13, captured_status: str = 'Returned'):
        self.logical = logical
        self.captured_n = captured_n
        self.captured_status = captured_status

    def scalar(self, sql):
        if 'OBJECT_ID' in str(sql):
            return 1
        return None

    def execute(self, sql, params=None):
        text = str(sql)
        if 'RevisedDraftCreated' in text:
            if self.logical is None:
                return _Maps(first=None)
            return _Maps(first={'logical_version_number': self.logical})
        if 'MAX(version_number)' in text or 'ORDER BY version_number DESC' in text:
            return _Maps(
                first={
                    'version_number': self.captured_n,
                    'version_status': self.captured_status,
                },
            )
        return _Maps(first=None)


def test_active_working_version_from_revised_draft_event():
    case_id = uuid4()
    session = _Session(logical=3, captured_n=2, captured_status='Returned')
    assert resolve_active_working_version_number(session, case_id, draft_status='Editable') == 3


def test_active_working_version_inferred_when_editable_after_returned_capture():
    case_id = uuid4()
    session = _Session(logical=None, captured_n=2, captured_status='Returned')
    assert resolve_active_working_version_number(session, case_id, draft_status='Editable') == 3


def test_active_working_version_none_when_locked():
    case_id = uuid4()
    session = _Session(logical=3, captured_n=2, captured_status='Returned')
    assert resolve_active_working_version_number(session, case_id, draft_status='Locked') is None
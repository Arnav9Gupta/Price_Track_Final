from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

from price_track.services.renewal_cola_snapshot import RenewalColaSnapshotService


class _OppReader:
    def __init__(self, opportunity):
        self._opportunity = opportunity

    def list_by_opportunity_ids(self, ids):
        return [self._opportunity] if self._opportunity else []


class _CaptureSession:
    """Minimal session for capture_eligible_if_missing (no existing snapshot)."""

    def __init__(self, *, opportunity_id='OPP-1', draft_status='Editable', cola_pct=Decimal('0.03')):
        self.opportunity_id = opportunity_id
        self.draft_status = draft_status
        self.cola_pct = cola_pct
        self.draft_id = uuid4()
        self.inserted_events: list[dict] = []
        self._case_event_snap: dict | None = None

    def scalar(self, query, params=None):
        sql = str(query)
        if 'OBJECT_ID' in sql and 'case_event' in sql:
            return 1
        if 'draft_status' in sql and 'working_draft' in sql:
            return self.draft_status
        if 'draft_id' in sql and 'working_draft' in sql:
            return self.draft_id
        if 'MAX(version_number)' in sql or 'pricing_version' in sql:
            return None
        if 'FROM dbo.auth_users' in sql:
            return None
        return None

    def execute(self, query, params=None):
        sql = str(query)
        params = params or {}
        if 'INSERT INTO pt.case_event' in sql:
            import json

            details = json.loads(params.get('details') or '{}')
            self.inserted_events.append(details)
            self._case_event_snap = {
                'event_id': uuid4(),
                'details_json': params.get('details'),
                'occurred_at': None,
                'actor_user_id': uuid4(),
            }
            return SimpleNamespace(rowcount=1)
        if 'FROM pt.case_event' in sql and params.get('etype') == 'RenewalDraftCola':
            return SimpleNamespace(
                mappings=lambda: SimpleNamespace(
                    first=lambda: self._case_event_snap,
                ),
            )
        if 'FROM pt.case_event' in sql:
            return SimpleNamespace(mappings=lambda: SimpleNamespace(first=lambda: None))
        if 'FROM pt.pricing_case' in sql:
            return SimpleNamespace(
                mappings=lambda: SimpleNamespace(
                    first=lambda: {'opportunity_id': self.opportunity_id},
                ),
            )
        if 'draft_status' in sql and 'working_draft' in sql:
            return SimpleNamespace(scalar=lambda: self.draft_status)
        if 'FROM pt.working_draft' in sql and 'discount_pct' not in sql:
            return SimpleNamespace(mappings=lambda: SimpleNamespace(first=lambda: None))
        if 'FROM pt.cola_rule' in sql and 'LOWER' in sql:
            return SimpleNamespace(scalar_one_or_none=lambda: 'APAC')
        if 'FROM pt.cola_rule' in sql and 'TOP (1)' in sql:
            return SimpleNamespace(
                mappings=lambda: SimpleNamespace(
                    first=lambda: {
                        'cola_rule_id': uuid4(),
                        'cola_pct': self.cola_pct,
                        'effective_from': None,
                        'configured_by': None,
                    },
                ),
            )
        if 'FROM pt.case_assignment' in sql:
            return SimpleNamespace(scalar=lambda: None)
        return SimpleNamespace(mappings=lambda: SimpleNamespace(first=lambda: None))


def test_capture_eligible_writes_snapshot_for_editable_renewal():
    case_id = uuid4()
    session = _CaptureSession()
    reader = _OppReader({'opportunity_type': 'Renewal', 'region': 'APAC'})
    svc = RenewalColaSnapshotService(session, opportunity_reader=reader)
    stage = svc.capture_eligible_if_missing(case_id, notify_cp=False)
    assert stage is None
    assert session.inserted_events
    assert session.inserted_events[0]['cola_pct'] == 3.0
    assert session.inserted_events[0]['region_ref'] == 'APAC'
    assert svc.resolve_fraction(case_id) == Decimal('0.03')


def test_incomplete_snapshot_allows_recovery_capture():
    case_id = uuid4()
    session = _CaptureSession()
    session._case_event_snap = {
        'event_id': uuid4(),
        'details_json': '{"version_number": 1, "cola_pct": null}',
        'occurred_at': None,
        'actor_user_id': uuid4(),
    }
    reader = _OppReader({'opportunity_type': 'Renewal', 'region': 'APAC'})
    svc = RenewalColaSnapshotService(session, opportunity_reader=reader)
    assert svc.capture_if_missing(case_id, notify_cp=False) is True
    assert session.inserted_events[-1]['cola_pct'] == 3.0


def test_capture_eligible_skips_without_opportunity_reader():
    case_id = uuid4()
    session = _CaptureSession()
    svc = RenewalColaSnapshotService(session, opportunity_reader=None)
    stage = svc.capture_eligible_if_missing(case_id, notify_cp=False)
    assert stage == 'opportunity catalog reader not configured'
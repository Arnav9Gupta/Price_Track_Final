"""Four focused Step 6G reviewer-preparation tests (no database writes)."""
from datetime import datetime, timedelta, timezone
from uuid import UUID

from price_track.services.reviewers import ReviewerResolver, ReviewerStage

ACTOR = UUID('00000000-0000-0000-0000-000000000001')
OTHER = UUID('00000000-0000-0000-0000-000000000002')
THIRD = UUID('00000000-0000-0000-0000-000000000003')
NOW = datetime(2026, 11, 26, tzinfo=timezone.utc)


class Directory:
    def __init__(self, assignments, permitted=False):
        self.rows = assignments
        self.permitted = permitted
        self.permissions_checked = []

    def assignments(self, role):
        return [r for r in self.rows if r['role_key'] == role]

    def grants(self, role, permission):
        self.permissions_checked.append((role, permission))
        return self.permitted


def assignment(user=OTHER, **overrides):
    row = dict(user_id=user, role_key='pt_sandbox_delivery', scope_type='organization',
               scope_key=None, scope_key_norm='', starts_at=None, ends_at=None,
               revoked_at=None)
    row.update(overrides)
    return row


def resolve(directory, stages=None, *, active=True, submitter=ACTOR, scope_key='',
            role_mapping=None, permission_mapping=None):
    resolver = ReviewerResolver(directory, role_mapping or {'Delivery': 'pt_sandbox_delivery'},
                                permission_mapping if permission_mapping is not None
                                else {'Delivery': 'pricing.approve'})
    return resolver.resolve(stages or [ReviewerStage('Delivery', 1)], submitter_id=submitter,
                            scope_type='organization', scope_key=scope_key,
                            governance_active=active, now=NOW)


def test_6g_auth_01_active_assignment_and_exact_scope():
    rows = [assignment(starts_at=NOW + timedelta(days=1)),
            assignment(revoked_at=NOW),
            assignment(ends_at=NOW)]
    assert resolve(Directory(rows, True))[0].outcome == 'NO_ASSIGNMENT'
    assert resolve(Directory([assignment(scope_key='other', scope_key_norm='other')], True))[0].outcome == 'SCOPE_MISMATCH'
    found = resolve(Directory([assignment(starts_at=NOW - timedelta(days=1))], True))[0]
    assert found.outcome == 'RESOLVED' and found.reviewer_id == OTHER


def test_6g_auth_02_explicit_permission_is_required():
    directory = Directory([assignment()], False)
    assert resolve(directory)[0].outcome == 'MISSING_PERMISSION'
    assert directory.permissions_checked == [('pt_sandbox_delivery', 'pricing.approve')]
    assert resolve(Directory([assignment()], True), permission_mapping={})[0].outcome == 'MISSING_PERMISSION'


def test_6g_auth_03_sequential_stage_and_separation_of_duties():
    stages = [ReviewerStage('Delivery', 1), ReviewerStage('Delivery', 2)]
    assert [s.outcome for s in resolve(Directory([assignment()], True), stages)] == [
        'RESOLVED', 'CONFIGURATION_INACTIVE']
    assert resolve(Directory([assignment(ACTOR)], True))[0].outcome == 'SELF_APPROVAL_BLOCKED'
    assert [s.outcome for s in resolve(Directory([assignment()], True), stages, active=False)] == [
        'CONFIGURATION_INACTIVE', 'CONFIGURATION_INACTIVE']
    class Route:
        def approvers(self, band_id):
            assert band_id == 'b1'
            return [dict(approver_role_key='Delivery', sequence_number=n,
                         approval_mode='Sequential') for n in (1, 2)]
    resolver = ReviewerResolver(Directory([assignment()], True),
                                {'Delivery': 'pt_sandbox_delivery'}, {'Delivery': 'pricing.approve'})
    result = resolver.resolve_band({'band_id': 'b1'}, Route(), completed_sequences={1},
                                   submitter_id=ACTOR, scope_type='organization', scope_key='',
                                   governance_active=True, now=NOW)
    assert [x.outcome for x in result] == ['CONFIGURATION_INACTIVE', 'RESOLVED']


def test_6g_auth_04_unmapped_leadership_and_multiple_candidates():
    unresolved = resolve(Directory([]), [ReviewerStage('Leadership Review', 1)],
                         role_mapping={'Leadership Review': None})[0]
    assert unresolved.outcome == 'UNMAPPED_ROLE'
    mixed = resolve(Directory([assignment(), assignment(THIRD)], True))[0]
    assert mixed.outcome == 'AMBIGUOUS_ASSIGNMENT' and mixed.reviewer_id is None
    # An eligible second user does not turn the submitter's assignment into a safe choice.
    assert resolve(Directory([assignment(ACTOR), assignment(OTHER)], True))[0].outcome == 'AMBIGUOUS_ASSIGNMENT'

"""Step 6H agreement rules without storage."""
from price_track.services.agreement_workflow import (
    assess_agreement_status_blockers,
    assess_finalize_blockers,
    validate_response_shape,
)


def test_status_blocked_without_storage():
    version = {'version_status': 'Approved', 'version_id': 'v1'}
    blockers = assess_agreement_status_blockers(version, approval_complete=True)
    assert 'Pricing version is not approved' not in blockers
    assert any('storage contract' in b.casefold() for b in blockers)


def test_validate_accepted_requires_reference_shape():
    errors = validate_response_shape('Accepted', None, 'ok')
    assert errors


def test_finalize_accumulates_blockers():
    base = ['Pricing version is not approved']
    full = assess_finalize_blockers(base)
    assert len(full) > len(base)
    assert any('immutable accepted client response' in b.casefold() for b in full)
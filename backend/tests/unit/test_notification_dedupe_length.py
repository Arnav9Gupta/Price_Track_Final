"""Dedupe keys must fit pt.notification_event.dedupe_key."""
import uuid

from price_track.services.notification_messages import (
    MAX_DEDUPE_KEY_LEN,
    low_cm_dedupe_key,
    workflow_dedupe_key,
)


def test_workflow_and_low_cm_dedupe_under_limit():
    rid = str(uuid.uuid4())
    uid = str(uuid.uuid4())
    wf = workflow_dedupe_key(approval_request_id=rid, transition='awaiting_sales_lead', recipient_user_id=uid)
    lcm = low_cm_dedupe_key(approval_request_id=rid, recipient_user_id=uid)
    assert len(wf) <= MAX_DEDUPE_KEY_LEN
    assert len(lcm) <= MAX_DEDUPE_KEY_LEN
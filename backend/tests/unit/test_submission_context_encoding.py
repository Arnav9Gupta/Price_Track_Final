"""PTSUBMIT CONTEXT_INFO must align with step6g_submission_workflow_apply.sql trigger."""
from price_track.repositories.approval_writes import SUBMIT_CONTEXT_INFO, SUBMIT_CONTEXT_TOKEN


def test_submit_context_is_128_byte_ascii_padded_token():
    assert len(SUBMIT_CONTEXT_INFO) == 128
    assert SUBMIT_CONTEXT_INFO[: len(SUBMIT_CONTEXT_TOKEN)] == SUBMIT_CONTEXT_TOKEN
    assert SUBMIT_CONTEXT_INFO[len(SUBMIT_CONTEXT_TOKEN) :] == b'\x00' * (
        128 - len(SUBMIT_CONTEXT_TOKEN)
    )


def test_sql_server_expected_bytes_match_python_representation():
    expected = b'PTSUBMIT' + b'\x00' * 120
    assert SUBMIT_CONTEXT_INFO == expected
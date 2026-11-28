"""Static contract checks for the unapplied Step 6H SQL proposal."""
from pathlib import Path

SQL = (Path(__file__).parents[2] / 'migrations' /
       'step6h_client_agreement_proposal.sql').read_text(encoding='utf-8')


def test_step6h_tables_are_proposed_not_assumed():
    assert 'CREATE TABLE pt.client_response' in SQL
    assert 'CREATE TABLE pt.pricing_agreement' in SQL
    assert 'CREATE TABLE pt.agreement_financial_snapshot' in SQL
    assert 'CREATE TABLE pt.agreement_history_event' in SQL
    assert 'REVIEW ONLY' in SQL


def test_step6h_prevents_duplicate_acceptance():
    assert 'UX_client_response_version' in SQL
    assert "response_status=N'Accepted'" in SQL
from price_track.calculations.policy_gate import (
    ApprovedDecision, REQUIRED_QUOTE_DECISIONS, missing_decisions,
    quote_policy_readiness,
)


def decision(key, **overrides):
    data = dict(decision_id=key, selected_rule='Example approved rule',
                approver='Finance', approval_date='2026-11-25',
                effective_version='v1', evidence_reference='approved memo',
                expected_example='inputs and expected outputs')
    data.update(overrides)
    return ApprovedDecision(**data)


def test_no_decisions_fail_closed():
    assert missing_decisions({}) == REQUIRED_QUOTE_DECISIONS
    assert quote_policy_readiness({})['quote_calculation_enabled'] is False


def test_incomplete_record_is_not_approval():
    d = {key: decision(key) for key in REQUIRED_QUOTE_DECISIONS}
    d['FIN-01'] = decision('FIN-01', selected_rule='')
    assert missing_decisions(d) == ('FIN-01',)


def test_wrong_id_does_not_satisfy_requirement():
    d = {key: decision(key) for key in REQUIRED_QUOTE_DECISIONS}
    d['FIN-02'] = decision('FIN-03')
    assert missing_decisions(d) == ('FIN-02',)


def test_all_documented_does_not_enable_implementation():
    d = {key: decision(key) for key in REQUIRED_QUOTE_DECISIONS}
    result = quote_policy_readiness(d)
    assert result['decision_records_complete'] is True
    assert result['quote_calculation_enabled'] is False
    assert missing_decisions(d, include_projected_gm=True) == ('FIN-07', 'FIN-08', 'FIN-15')
    assert missing_decisions(d, include_fixed_overhead=True) == ('FIN-06',)

from price_track.services.financial_snapshot import approval_submission_snapshot_readiness


def test_stale_fin07_blocker_stripped_when_gm_present():
    raw = {
        'provisional_total_revenue': '100',
        'provisional_total_cost': '80',
        'actual_overall_gm_pct': '0.31',
        'blockers': ['FIN-07: no Vertical GM Master row for project vertical X'],
    }
    _, blockers = approval_submission_snapshot_readiness(raw)
    assert blockers == []
from price_track.services.opportunity_identity import normalize_opportunity_id


def test_normalize_opportunity_id_trims_and_uppercases():
    assert normalize_opportunity_id(' 006pt5a000000000011 ') == '006PT5A000000000011'


def test_normalize_opportunity_id_rejects_blank():
    assert normalize_opportunity_id('   ') is None
    assert normalize_opportunity_id(None) is None
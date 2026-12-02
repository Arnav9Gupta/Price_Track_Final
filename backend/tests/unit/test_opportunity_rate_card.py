from price_track.domain.opportunity_rate_card import (
    RATE_CARD_EXISTING,
    RATE_CARD_NEW,
    RATE_CARD_RENEWAL,
    is_renewal_rate_card,
    map_salesforce_opportunity_type_to_rate_card,
)


def test_salesforce_types_map_to_verified_rate_cards():
    assert map_salesforce_opportunity_type_to_rate_card('Renewal')[0] == RATE_CARD_RENEWAL
    assert map_salesforce_opportunity_type_to_rate_card('Expansion')[0] == RATE_CARD_EXISTING
    assert map_salesforce_opportunity_type_to_rate_card('New Business')[0] == RATE_CARD_NEW
    assert map_salesforce_opportunity_type_to_rate_card('renewal')[0] == RATE_CARD_RENEWAL


def test_renewal_detection_per_rate_card():
    assert is_renewal_rate_card(RATE_CARD_RENEWAL)
    assert not is_renewal_rate_card(RATE_CARD_EXISTING)
    assert not is_renewal_rate_card(RATE_CARD_NEW)
import assert from 'node:assert/strict';
import { TYPES } from '../domain/constants';
import { mapSalesforceOpportunityTypeToRateCard } from './liveRateCardType';

assert.equal(mapSalesforceOpportunityTypeToRateCard('Expansion').rateCardType, TYPES[1]);
assert.equal(mapSalesforceOpportunityTypeToRateCard('Existing Expansion').rateCardType, TYPES[1]);
assert.equal(mapSalesforceOpportunityTypeToRateCard('New Business').rateCardType, TYPES[2]);
assert.equal(mapSalesforceOpportunityTypeToRateCard('Existing New Business').rateCardType, TYPES[2]);
assert.equal(mapSalesforceOpportunityTypeToRateCard('Renewal').rateCardType, TYPES[0]);
assert.equal(mapSalesforceOpportunityTypeToRateCard('Existing Renewal').rateCardType, TYPES[0]);
assert.equal(mapSalesforceOpportunityTypeToRateCard('Unknown Picklist').unmapped, true);
assert.equal(mapSalesforceOpportunityTypeToRateCard('Expansion').sourceOpportunityType, 'Expansion');

console.log('liveRateCardType.selfcheck: ok');
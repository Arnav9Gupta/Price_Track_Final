import { strict as assert } from 'node:assert';
import { decodeDisplayText, displayCatalogItemName } from './displayText';
import { esc } from './format';

assert.equal(decodeDisplayText('Billing &amp; Invoicing Costs'), 'Billing & Invoicing Costs');
assert.equal(displayCatalogItemName('Billing &amp; Invoicing Costs'), 'Billing & Invoicing Costs');
assert.equal(esc('Billing & Invoicing Costs'), 'Billing &amp; Invoicing Costs');
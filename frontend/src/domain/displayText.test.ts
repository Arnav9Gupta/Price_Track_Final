import { strict as assert } from 'node:assert';
import { decodeDisplayText } from './displayText';

assert.equal(decodeDisplayText('Billing &amp; Invoicing Costs'), 'Billing & Invoicing Costs');
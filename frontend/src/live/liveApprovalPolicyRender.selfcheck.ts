/** Integration path: API payload → table rows (mirrors LiveAdministrationWorkspace). */
import assert from 'node:assert/strict';
import type { ApprovalPolicyPayload } from './liveAdminApi';
import { approvalPolicyTableBands } from './liveApprovalPolicyRender';

const payload9003: ApprovalPolicyPayload = {
  value_basis: 'Salesforce opportunity amount in USD.',
  reference_bands: [],
  verified_bands: [
    {
      opportunity_value: 'Below $250,000',
      gm_condition: 'Any GM',
      sequence: 'Sales Lead',
      source: 'sql_governance',
    },
    {
      opportunity_value: '$250,000–$1,000,000',
      gm_condition: 'GM > 50%',
      sequence: 'BU Head → Sales Lead',
      source: 'sql_governance',
    },
    {
      opportunity_value: '$250,000–$1,000,000',
      gm_condition: 'GM ≤ 50%',
      sequence: 'BU Head → Sales Lead → EVP',
      source: 'sql_governance',
    },
    {
      opportunity_value: 'Above $1,000,000',
      gm_condition: 'Any GM',
      sequence: 'BU Head → Sales Lead → EVP',
      source: 'sql_governance',
    },
  ],
  governance_active: true,
  governance_versions: [],
  delivery_margins: [],
  read_only: true,
  discrepancy_note: null,
};

const { rows, label } = approvalPolicyTableBands(payload9003);
assert.equal(label, 'Verified SQL governance');
assert.equal(rows.length, 4);
assert.equal(rows[1].gm_condition, 'GM > 50%');
assert.equal(rows[2].gm_condition, 'GM ≤ 50%');
assert.ok(!rows.some((r) => r.gm_condition.includes('&')));
assert.ok(!rows.some((r) => r.gm_condition.includes('≥') && r.gm_condition.includes('50%')));
assert.equal(rows[2].sequence, 'BU Head → Sales Lead → EVP');

console.log('liveApprovalPolicyRender.selfcheck: ok');
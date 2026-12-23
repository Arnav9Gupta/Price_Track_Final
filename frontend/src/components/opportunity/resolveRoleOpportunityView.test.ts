import { describe, expect, it } from 'vitest';
import { resolveDedicatedOpportunityView } from './resolveRoleOpportunityView';
import { USERS } from '../../domain/constants';
import { seedMinimalCase } from '../../test/seedMinimalCase';

function byId(id: string) {
  const user = USERS.find((u) => u.id === id);
  if (!user) throw new Error(`missing user ${id}`);
  return user;
}

describe('resolveDedicatedOpportunityView', () => {
  it('routes reviewers to pricing approval review', () => {
    const { c } = seedMinimalCase();
    expect(resolveDedicatedOpportunityView(byId('neha'), 'live', c, null, null)).toBe('pricing_approval_review');
  });

  it('routes Live Client Partner to approval review only when assigned approver', () => {
    const { c } = seedMinimalCase();
    expect(resolveDedicatedOpportunityView(byId('priya'), 'live', c, null, null)).toBeNull();
    const bundle = {
      approvalDetailsByVersion: {
        2: {
          request: { approval_request_id: 'req-cp', status: 'Pending' },
          steps: [
            {
              step_id: 's-cp',
              reviewer_user_id: 'cp-session',
              reviewer_role_key: 'client_partner',
              sequence_number: 1,
              status: 'Pending',
            },
          ],
          decisions: [],
          actionable: true,
        },
      },
    };
    expect(
      resolveDedicatedOpportunityView(byId('priya'), 'live', c, bundle as never, 'cp-session'),
    ).toBe('pricing_approval_review');
  });
});
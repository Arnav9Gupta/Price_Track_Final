import { describe, expect, it, vi } from 'vitest';
import { seedMinimalCase } from '../../test/seedMinimalCase';
import { submitLiveApprovalDecision } from './submitLiveApprovalDecision';

vi.mock('../../services/liveApiAdapter', () => ({
  postApprovalDecision: vi.fn(),
}));

import { postApprovalDecision } from '../../services/liveApiAdapter';

const postMock = vi.mocked(postApprovalDecision);

describe('submitLiveApprovalDecision', () => {
  it('rejects empty rework reason before API call', async () => {
    const { c } = seedMinimalCase();
    const bundle = {
      approvalDetailsByVersion: {
        2: {
          request: { approval_request_id: 'r1', status: 'Pending' },
          steps: [
            {
              step_id: 's1',
              reviewer_user_id: 'u1',
              reviewer_role_key: 'sales_lead',
              sequence_number: 1,
              status: 'Pending',
            },
          ],
        },
      },
    };
    await expect(
      submitLiveApprovalDecision(c, bundle as never, 'u1', 'Returned', '   '),
    ).rejects.toThrow(/reason is required/i);
    expect(postMock).not.toHaveBeenCalled();
  });
});
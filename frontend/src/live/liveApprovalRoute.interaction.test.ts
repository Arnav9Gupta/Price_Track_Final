import { describe, expect, it } from 'vitest';
import {
  approvalDetailFromVersionDetail,
  normalizeApprovalDecisions,
  normalizeApprovalSteps,
} from './liveApprovalRoute';

describe('approval detail normalization', () => {
  it('normalizes step rows from API-shaped unknown arrays', () => {
    const steps = normalizeApprovalSteps([
      {
        step_id: 's1',
        reviewer_role_key: 'sales_lead',
        reviewer_user_id: 'u1',
        sequence_number: 1,
        status: 'Pending',
      },
    ]);
    expect(steps).toEqual([
      {
        step_id: 's1',
        reviewer_role_key: 'sales_lead',
        reviewer_user_id: 'u1',
        reviewer_display_name: null,
        sequence_number: 1,
        status: 'Pending',
      },
    ]);
  });

  it('builds ApprovalDetail for pending live state overlay', () => {
    const detail = approvalDetailFromVersionDetail({
      request: {
        approval_request_id: 'r1',
        version_id: 'v2',
        status: 'Pending',
      },
      steps: [{ step_id: 's1', reviewer_role_key: 'sales_lead', sequence_number: 1, status: 'Pending' }],
      decisions: [{ step_id: 's1', decision: 'Request Changes', comments: 'Fix rates' }],
    });
    expect(detail?.request?.status).toBe('Pending');
    expect(normalizeApprovalDecisions(detail?.decisions).length).toBe(1);
    expect(detail?.steps?.[0]?.status).toBe('Pending');
  });
});
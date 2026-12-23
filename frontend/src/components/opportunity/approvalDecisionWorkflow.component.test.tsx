import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { seedMinimalCase } from '../../test/seedMinimalCase';
import { PricingApprovalReviewPage } from './PricingApprovalReviewPage';

describe('PricingApprovalReviewPage workflow UI', () => {
  it('does not render standalone reviewer comments section', () => {
    const src = readFileSync(resolve(__dirname, 'PricingApprovalReviewPage.tsx'), 'utf8');
    expect(src).not.toContain('role-opp-comments-sec');
    expect(src).not.toContain('Reviewer comments');
  });

  it('opens approve modal and only submits after confirmation', async () => {
    const user = userEvent.setup();
    const submit = vi.fn().mockResolvedValue(undefined);
    const { c: baseC, v, work, user: seedUser, db } = seedMinimalCase();
    const c = { ...baseC, vs: [{ ...v, state: 'Submitted' as const }] };
    const reviewer = { ...seedUser, id: 'neha', cls: 'rev' as const, role: 'BU Head', name: 'Neha Kapoor' };
    const bundle = {
      approvalDetailsByVersion: {
        2: {
          request: { approval_request_id: 'req-1', status: 'Pending' },
          steps: [
            {
              step_id: 's1',
              reviewer_user_id: 'session-1',
              reviewer_role_key: 'bu_head',
              sequence_number: 1,
              status: 'Pending',
            },
          ],
          decisions: [],
          actionable: true,
        },
      },
    };

    render(
      <PricingApprovalReviewPage
        c={c}
        v={v}
        work={work}
        user={reviewer}
        db={db}
        mode="live"
        liveCaseBundle={bundle as never}
        sessionUserId="session-1"
        onBack={() => undefined}
        onClose={() => undefined}
        onSubmitDecision={submit}
      />,
    );

    await user.click(screen.getByRole('button', { name: /^Approve$/ }));
    expect(screen.getByRole('heading', { name: 'Approve Pricing Proposal' })).toBeInTheDocument();
    expect(submit).not.toHaveBeenCalled();

    await user.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(screen.queryByRole('heading', { name: 'Approve Pricing Proposal' })).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /^Reject$/ }));
    const confirmReject = screen.getByRole('button', { name: 'Confirm Rejection' });
    expect(confirmReject).toBeDisabled();
    await user.type(screen.getByPlaceholderText(/Explain why/), 'Policy breach');
    await user.click(confirmReject);
    await waitFor(() => expect(submit).toHaveBeenCalledWith('Rejected', 'Policy breach'));
  });

  it('preserves modal text when submission fails', async () => {
    const user = userEvent.setup();
    const submit = vi.fn().mockRejectedValue(new Error('Decision blocked'));
    const { c: baseC, v, work, user: seedUser, db } = seedMinimalCase();
    const c = { ...baseC, vs: [{ ...v, state: 'Submitted' as const }] };
    const reviewer = { ...seedUser, id: 'neha', cls: 'rev' as const, role: 'BU Head', name: 'Neha Kapoor' };
    const bundle = {
      approvalDetailsByVersion: {
        2: {
          request: { approval_request_id: 'req-1', status: 'Pending' },
          steps: [
            {
              step_id: 's1',
              reviewer_user_id: 'session-1',
              reviewer_role_key: 'bu_head',
              sequence_number: 1,
              status: 'Pending',
            },
          ],
          decisions: [],
          actionable: true,
        },
      },
    };

    render(
      <PricingApprovalReviewPage
        c={c}
        v={v}
        work={work}
        user={reviewer}
        db={db}
        mode="live"
        liveCaseBundle={bundle as never}
        sessionUserId="session-1"
        onBack={() => undefined}
        onClose={() => undefined}
        onSubmitDecision={submit}
      />,
    );

    await user.click(screen.getByRole('button', { name: /Return for rework/ }));
    const area = screen.getByPlaceholderText(/Specify the changes/);
    await user.type(area, 'Adjust bench loading');
    await user.click(screen.getByRole('button', { name: 'Confirm Return for Rework' }));
    await waitFor(() => expect(screen.getByText('Decision blocked')).toBeInTheDocument());
    expect((area as HTMLTextAreaElement).value).toBe('Adjust bench loading');
  });
});
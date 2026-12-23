import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { ReviewSection } from './CaseOverlay';
import { defaultUiState } from '../../state/defaultUi';
import { seedApprovalReviewCase, viewerUser } from '../../test/seedApprovalReviewCase';

describe('ReviewSection approval controls', () => {
  it('hides inline decision controls in Live mode (dedicated approval workspace)', () => {
    const { c, v, user, db } = seedApprovalReviewCase();
    render(
      <ReviewSection
        c={c}
        v={v}
        user={user}
        db={db}
        ui={defaultUiState}
        mode="live"
        setUi={() => undefined}
        persist={() => undefined}
        onValidateHrPrice={() => undefined}
        onValidateLegacyHr={() => undefined}
        onRevise={() => undefined}
        onDecide={() => undefined}
        onNegotiate={() => null}
      />,
    );
    expect(screen.queryByLabelText(/Decision reason/i)).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /^Approve/i })).not.toBeInTheDocument();
  });

  it('shows required approvals journey and chained approve label in Preview', () => {
    const { c, v, user, db } = seedApprovalReviewCase();
    render(
      <ReviewSection
        c={c}
        v={v}
        user={user}
        db={db}
        ui={defaultUiState}
        mode="preview"
        setUi={() => undefined}
        persist={() => undefined}
        onValidateHrPrice={() => undefined}
        onValidateLegacyHr={() => undefined}
        onRevise={() => undefined}
        onDecide={() => undefined}
        onNegotiate={() => null}
      />,
    );
    expect(screen.getByText(/Review & History/i)).toBeInTheDocument();
    expect(screen.getByText('Waiting for prior approval')).toBeInTheDocument();
    expect(screen.getByText('Neha Kapoor')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Approve and send to next reviewer/i })).toBeInTheDocument();
  });

  it('blocks non-active reviewers from decision buttons', () => {
    const { c, v, db } = seedApprovalReviewCase();
    const onlooker = viewerUser();
    render(
      <ReviewSection
        c={c}
        v={v}
        user={onlooker}
        db={db}
        ui={defaultUiState}
        mode="live"
        setUi={() => undefined}
        persist={() => undefined}
        onValidateHrPrice={() => undefined}
        onValidateLegacyHr={() => undefined}
        onRevise={() => undefined}
        onDecide={() => undefined}
        onNegotiate={() => null}
      />,
    );
    expect(screen.queryByRole('button', { name: /^Approve/i })).not.toBeInTheDocument();
    expect(screen.getByText(/Only the assigned active reviewer can decide/i)).toBeInTheDocument();
  });

  it('fires return and approve with reason from textarea in Preview', async () => {
    const userEvt = userEvent.setup();
    const onDecide = vi.fn();
    const { c, v, user, db } = seedApprovalReviewCase();
    render(
      <ReviewSection
        c={c}
        v={v}
        user={user}
        db={db}
        ui={defaultUiState}
        mode="preview"
        setUi={() => undefined}
        persist={() => undefined}
        onValidateHrPrice={() => undefined}
        onValidateLegacyHr={() => undefined}
        onRevise={() => undefined}
        onDecide={onDecide}
        onNegotiate={() => null}
      />,
    );
    const reason = screen.getByLabelText(/Decision reason/i);
    await userEvt.type(reason, 'Looks good');
    await userEvt.click(screen.getByRole('button', { name: /Approve and send to next reviewer/i }));
    expect(onDecide).toHaveBeenCalledWith('Approved', 'Looks good');
    onDecide.mockClear();
    await userEvt.clear(reason);
    await userEvt.type(reason, 'Fix rates');
    await userEvt.click(screen.getByRole('button', { name: /Return for rework/i }));
    expect(onDecide).toHaveBeenCalledWith('Returned', 'Fix rates');
  });

  it('uses final Approve label on last step in Preview', () => {
    const route = {
      ver: 2,
      steps: [{ role: 'EVP' as const, who: 'EVP', dec: null }],
    };
    const { c, v, user, db } = seedApprovalReviewCase({
      status: 'Awaiting EVP Approval',
      route,
      userId: 'evpfinance',
    });
    if (c.route?.steps[0]) c.route.steps[0].who = user.name;
    render(
      <ReviewSection
        c={c}
        v={v}
        user={user}
        db={db}
        ui={defaultUiState}
        mode="preview"
        setUi={() => undefined}
        persist={() => undefined}
        onValidateHrPrice={() => undefined}
        onValidateLegacyHr={() => undefined}
        onRevise={() => undefined}
        onDecide={() => undefined}
        onNegotiate={() => null}
      />,
    );
    expect(screen.getByRole('button', { name: /^Approve$/i })).toBeInTheDocument();
    expect(screen.queryByText(/send to next reviewer/i)).not.toBeInTheDocument();
  });
});
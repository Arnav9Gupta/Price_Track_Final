import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi, beforeEach, afterEach } from 'vitest';
import { useState } from 'react';
import { USERS } from '../../domain/constants';
import { AppDataProvider } from '../../context/AppDataContext';
import { CaseOverlay } from './CaseOverlay';
import { seedMinimalCase } from '../../test/seedMinimalCase';
import { buildAppDataContextValue, openUi } from '../../test/buildAppDataContextValue';
import { seedApprovalReviewCase } from '../../test/seedApprovalReviewCase';

vi.mock('../../services/liveApiAdapter', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../services/liveApiAdapter')>();
  return {
    ...actual,
    fetchMasterCostRate: vi.fn().mockResolvedValue({ cost_per_hour: 48, price_per_hour: 95 }),
  };
});

vi.mock('../opportunity/RoleOpportunityRouter', () => ({
  RoleOpportunityRouter: () => (
    <div role="dialog" aria-label="Opportunity detail">
      dedicated route
    </div>
  ),
}));

function hookErrors(): string[] {
  return (console.error as { mock?: { calls: unknown[][] } }).mock?.calls
    .map((c) => String(c[0]))
    .filter((m) => /hooks|hook order|Rendered more hooks/i.test(m)) ?? [];
}

describe('CaseOverlay runtime hook order', () => {
  beforeEach(() => {
    vi.spyOn(console, 'error').mockImplementation(() => undefined);
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders nothing when no opportunity is open', () => {
    const { c, db, user } = seedMinimalCase();
    const value = buildAppDataContextValue(db, user, { ...openUi(c.id, 2, null), open: null });
    const { container } = render(
      <AppDataProvider value={value}>
        <CaseOverlay />
      </AppDataProvider>,
    );
    expect(container.firstChild).toBeNull();
    expect(hookErrors()).toHaveLength(0);
  });

  it('shows loading shell when work is not hydrated yet', () => {
    const { c, v, db, user } = seedMinimalCase();
    const value = buildAppDataContextValue(db, user, openUi(c.id, v.n, null), 'live', {
      liveCaseLoading: true,
    });
    render(
      <AppDataProvider value={value}>
        <CaseOverlay />
      </AppDataProvider>,
    );
    expect(screen.getByText(/Loading case and resources/i)).toBeInTheDocument();
    expect(hookErrors()).toHaveLength(0);
  });

  it('survives loading → ready transition without hook-order violations', async () => {
    const { c, v, work, db, user } = seedMinimalCase();
    function Harness() {
      const [ready, setReady] = useState(false);
      const ui = openUi(c.id, v.n, ready ? work : null);
      const value = buildAppDataContextValue(db, user, ui, 'live', {
        liveCaseLoading: !ready,
        liveActions: { saveDraft: async () => undefined } as never,
      });
      return (
        <AppDataProvider value={value}>
          <button type="button" onClick={() => setReady(true)}>
            hydrate
          </button>
          <CaseOverlay />
        </AppDataProvider>
      );
    }
    render(<Harness />);
    expect(screen.getByText(/Loading case and resources/i)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'hydrate' }));
    expect(screen.getByRole('dialog', { name: /Manage pricing case/i })).toBeInTheDocument();
    expect(hookErrors()).toHaveLength(0);
  });

  it('renders hydrate error UI without throwing', () => {
    const { c, v, db, user } = seedMinimalCase();
    const value = buildAppDataContextValue(db, user, openUi(c.id, v.n, null), 'live', {
      liveCaseHydrateError: 'Network failed',
      liveActions: { reloadOpenCase: async () => undefined } as never,
    });
    render(
      <AppDataProvider value={value}>
        <CaseOverlay />
      </AppDataProvider>,
    );
    expect(screen.getByText(/Could not load Working Draft resources/i)).toBeInTheDocument();
    expect(hookErrors()).toHaveLength(0);
  });

  it('routes HR SPOC to dedicated workspace without working draft', () => {
    const { c, v, db } = seedMinimalCase();
    const user = USERS.find((u) => u.id === 'hr1')!;
    const value = buildAppDataContextValue(db, user, openUi(c.id, v.n, null), 'live');
    render(
      <AppDataProvider value={value}>
        <CaseOverlay />
      </AppDataProvider>,
    );
    expect(screen.getByText('dedicated route')).toBeInTheDocument();
    expect(hookErrors()).toHaveLength(0);
  });

  it('routes dedicated reviewer without working draft', () => {
    const { c, v, db } = seedApprovalReviewCase();
    const user = USERS.find((u) => u.id === 'neha')!;
    const value = buildAppDataContextValue(db, user, openUi(c.id, v.n, null), 'live');
    render(
      <AppDataProvider value={value}>
        <CaseOverlay />
      </AppDataProvider>,
    );
    expect(screen.getByText('dedicated route')).toBeInTheDocument();
    expect(hookErrors()).toHaveLength(0);
  });

  it('renders standard Tech COE workspace when draft is available', () => {
    const { c, v, work, db, user } = seedMinimalCase();
    const value = buildAppDataContextValue(db, user, openUi(c.id, v.n, work), 'live');
    render(
      <AppDataProvider value={value}>
        <CaseOverlay />
      </AppDataProvider>,
    );
    expect(screen.getByRole('dialog', { name: /Manage pricing case/i })).toBeInTheDocument();
    expect(hookErrors()).toHaveLength(0);
  });
});
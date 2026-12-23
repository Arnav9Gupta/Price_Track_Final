import { render, screen, within } from '@testing-library/react';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { describe, expect, it, vi } from 'vitest';
import { USERS } from '../../domain/constants';
import { defaultUiState } from '../../state/defaultUi';
import { seedMinimalCase } from '../../test/seedMinimalCase';
import { seedApprovalReviewCase } from '../../test/seedApprovalReviewCase';
import { AppDataProvider, type AppDataContextValue } from '../../context/AppDataContext';
import { ReviewSection } from '../case/CaseOverlay';
import { PricingApprovalReviewPage } from './PricingApprovalReviewPage';
import { EmployeeCostRequestPage } from './EmployeeCostRequestPage';
import { RoleOpportunityRouter } from './RoleOpportunityRouter';
import { LIVE_STANDALONE_COMMENTS_EXCLUDED_USER_IDS } from '../../live/roleStandaloneCommentsPolicy';
import { resolveDedicatedOpportunityView } from './resolveRoleOpportunityView';

vi.mock('../../services/liveApiAdapter', () => ({
  fetchHrEmployeeCostWorkspace: vi.fn().mockResolvedValue({
    schema_ok: true,
    has_active_request: true,
    can_edit: true,
    request: { status: 'Assigned', hr_comments: '', employees: [], assigned_hr_spoc: 'HR SPOC 1' },
    summary: { requested_employees: 0, details_provided: 0, pending_details: 0 },
    history: [],
  }),
  postHrEmployeeCostSaveDraft: vi.fn(),
  postHrEmployeeCostSubmit: vi.fn(),
}));

const SEVEN = [
  ['Sales Lead', 'saleslead'],
  ['Client Partner', 'priya'],
  ['BU Head', 'neha'],
  ['EVP', 'evpfinance'],
  ['CEO', 'ceo'],
  ['HR SPOC 1', 'hr1'],
  ['HR SPOC 2', 'hr2'],
] as const;

function byId(id: string) {
  const user = USERS.find((u) => u.id === id);
  if (!user) throw new Error(`missing demo user ${id}`);
  return user;
}

function assertNoStandaloneComments(container: HTMLElement) {
  const text = container.textContent ?? '';
  expect(text).not.toMatch(/Reviewer [Cc]omments/);
  expect(text).not.toMatch(/HR [Cc]omments or additional information/);
  expect(container.querySelector('.role-opp-comments-sec')).toBeNull();
  expect(within(container).queryByLabelText(/Decision reason/i)).toBeNull();
}

describe('Live standalone comments exclusion — seven demo identities', () => {
  it('policy lists exactly the seven required user ids', () => {
    expect([...LIVE_STANDALONE_COMMENTS_EXCLUDED_USER_IDS].sort()).toEqual(
      ['ceo', 'evpfinance', 'hr1', 'hr2', 'neha', 'priya', 'saleslead'].sort(),
    );
  });

  for (const [label, id] of SEVEN) {
    it(`${label}: dedicated Live view never renders standalone comments markup`, () => {
      const user = byId(id);
      const { c, v, work, db } = seedMinimalCase();
      const dedicated = resolveDedicatedOpportunityView(user, 'live', c, null, null);
      if (id === 'priya') {
        expect(dedicated).toBeNull();
      } else if (user.cls === 'hr') {
        expect(dedicated).toBe('employee_cost_request');
      } else if (user.cls === 'rev') {
        expect(dedicated).toBe('pricing_approval_review');
      }

      if (user.cls === 'rev') {
        const { container } = render(
          <PricingApprovalReviewPage
            c={{ ...c, vs: [{ ...v, state: 'Submitted' }] }}
            v={v}
            work={work}
            user={user}
            db={db}
            mode="live"
            liveCaseBundle={null}
            sessionUserId={null}
            onBack={() => undefined}
            onClose={() => undefined}
            onSubmitDecision={async () => undefined}
          />,
        );
        assertNoStandaloneComments(container);
        expect(screen.getByRole('button', { name: /^Approve$/ })).toBeInTheDocument();
      }

      if (user.cls === 'hr') {
        const { container } = render(
          <EmployeeCostRequestPage
            c={c}
            v={v}
            user={user}
            db={db}
            mode="live"
            onBack={() => undefined}
            onClose={() => undefined}
            persist={() => undefined}
          />,
        );
        assertNoStandaloneComments(container);
        expect(screen.getByRole('button', { name: 'Upload Details' })).toBeInTheDocument();
      }
    });
  }

  it('Client Partner: Live CaseOverlay Review & History has no standalone comment controls', () => {
    const { c, v, work, db } = seedApprovalReviewCase({ userId: 'priya' });
    const user = byId('priya');
    const value: AppDataContextValue = {
      mode: 'live',
      db,
      ui: { ...defaultUiState(), open: { id: c.id, v: v.n }, work },
      user,
      persist: () => undefined,
      setUi: () => undefined,
      setDb: () => undefined,
      toast: () => undefined,
      resetAll: () => undefined,
      openCase: () => undefined,
      liveCaseBundle: null,
      liveActions: null,
      liveSessionUserId: null,
      livePersonaEpoch: 0,
      closeCase: () => undefined,
      pushNav: () => undefined,
      deckBack: () => undefined,
      ask: async () => 'n',
      resolveDialog: () => undefined,
    };
    const { container } = render(
      <AppDataProvider value={value}>
        <ReviewSection
          c={c}
          v={v}
          user={user}
          db={db}
          ui={value.ui}
          mode="live"
          setUi={() => undefined}
          persist={() => undefined}
          onValidateHrPrice={() => undefined}
          onValidateLegacyHr={() => undefined}
          onRevise={() => undefined}
          onDecide={() => undefined}
          onNegotiate={() => null}
        />
      </AppDataProvider>,
    );
    assertNoStandaloneComments(container);
    expect(screen.getByText(/Review & History/i)).toBeInTheDocument();
  });

  it('HR SPOC: RoleOpportunityRouter renders without workspace work loaded', () => {
    const { c, v, db } = seedMinimalCase();
    const user = byId('hr1');
    const value: AppDataContextValue = {
      mode: 'live',
      db,
      ui: { ...defaultUiState(), open: { id: c.id, v: v.n }, work: null },
      user,
      persist: () => undefined,
      setUi: () => undefined,
      setDb: () => undefined,
      toast: () => undefined,
      resetAll: () => undefined,
      openCase: () => undefined,
      liveCaseBundle: null,
      liveActions: null,
      liveSessionUserId: null,
      livePersonaEpoch: 0,
      closeCase: () => undefined,
      pushNav: () => undefined,
      deckBack: () => undefined,
      ask: async () => 'n',
      resolveDialog: () => undefined,
    };
    const { container } = render(
      <AppDataProvider value={value}>
        <RoleOpportunityRouter />
      </AppDataProvider>,
    );
    expect(screen.getByRole('button', { name: 'Upload Details' })).toBeInTheDocument();
    assertNoStandaloneComments(container);
  });
});

describe('Live production bundle', () => {
  it('does not ship removed standalone Reviewer Comments markup strings', () => {
    const distDir = resolve(__dirname, '../../dist/assets');
    if (!existsSync(distDir)) return;
    const bundle = readdirSync(distDir)
      .filter((name: string) => name.startsWith('index-') && name.endsWith('.js'))
      .map((name: string) => readFileSync(join(distDir, name), 'utf8'))
      .join('\n');
    expect(bundle).not.toContain('Reviewer comments');
    expect(bundle).not.toContain('role-opp-comments-sec');
    expect(bundle).not.toContain('HR comments or additional information');
  });
});

describe('Historical comments remain in Review & History', () => {
  it('shows prior decision reason text in approval journey', () => {
    const { c, v, user, db } = seedApprovalReviewCase({
      route: {
        ver: 2,
        steps: [
          {
            role: 'BU',
            who: 'Neha Kapoor',
            dec: { d: 'Approved', reason: 'Prior cycle note', ts: '2026-01-01T00:00:00Z' },
          },
          { role: 'SalesLead', who: 'Sales Lead', dec: null },
        ],
      },
    });
    render(
      <ReviewSection
        c={c}
        v={v}
        user={user}
        db={db}
        ui={defaultUiState()}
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
    expect(screen.getByText(/Prior cycle note/)).toBeInTheDocument();
  });
});
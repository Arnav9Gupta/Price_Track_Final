import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi, beforeEach, afterEach } from 'vitest';
import { useState } from 'react';
import { AppDataProvider } from '../../context/AppDataContext';
import { ScenarioFlyout } from './ScenarioFlyout';
import { seedMinimalCase } from '../../test/seedMinimalCase';
import { buildAppDataContextValue, openUi } from '../../test/buildAppDataContextValue';
import { defaultUiState } from '../../state/defaultUi';

vi.mock('../../services/liveApiAdapter', () => ({
  fetchMasterCostRate: vi.fn().mockResolvedValue({ cost_per_hour: 48, price_per_hour: 95 }),
  fetchHrEmployeeCostWorkspace: vi.fn().mockResolvedValue({ schema_ok: true, has_active_request: false }),
  liveApiErrorMessage: (e: unknown) => (e instanceof Error ? e.message : String(e)),
}));

function hookErrors(): string[] {
  return (console.error as { mock?: { calls: unknown[][] } }).mock?.calls
    .map((c) => String(c[0]))
    .filter((m) => /hooks|hook order|Rendered more hooks/i.test(m)) ?? [];
}

describe('ScenarioFlyout runtime hook order', () => {
  beforeEach(() => {
    vi.spyOn(console, 'error').mockImplementation(() => undefined);
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders nothing when simulator prerequisites are missing', () => {
    const { c, v, db, user } = seedMinimalCase();
    const value = buildAppDataContextValue(db, user, { ...openUi(c.id, v.n, null), scenarioOpen: null });
    const { container } = render(
      <AppDataProvider value={value}>
        <ScenarioFlyout onBack={() => undefined} />
      </AppDataProvider>,
    );
    expect(container.firstChild).toBeNull();
    expect(hookErrors()).toHaveLength(0);
  });

  it('survives closed → open simulator transition', () => {
    const { c, v, work, db, user } = seedMinimalCase();
    function Harness({ openSim }: { openSim: boolean }) {
      const ui = {
        ...openUi(c.id, v.n, work),
        scenarioOpen: openSim ? { caseId: c.id } : null,
      };
      const value = buildAppDataContextValue(db, user, ui, 'live', {
        liveActions: {
          refreshScenarios: async () => undefined,
          compareScenariosApi: async () => undefined,
        } as never,
      });
      return (
        <AppDataProvider value={value}>
          <ScenarioFlyout onBack={() => undefined} />
        </AppDataProvider>,
      );
    }
    const { rerender } = render(<Harness openSim={false} />);
    rerender(<Harness openSim={true} />);
    expect(screen.getByRole('region', { name: 'Pricing alternatives' })).toBeInTheDocument();
    expect(hookErrors()).toHaveLength(0);
  });

  it('handles work-null → work-ready while simulator flag is set', async () => {
    const { c, v, work, db, user } = seedMinimalCase();
    function Harness() {
      const [ready, setReady] = useState(false);
      const ui = {
        ...defaultUiState(),
        open: { id: c.id, v: v.n },
        work: ready ? work : null,
        scenarioOpen: { caseId: c.id },
      };
      const value = buildAppDataContextValue(db, user, ui, 'live', {
        liveActions: {
          refreshScenarios: async () => undefined,
          compareScenariosApi: async () => undefined,
        } as never,
      });
      return (
        <AppDataProvider value={value}>
          <button type="button" onClick={() => setReady(true)}>
            load
          </button>
          <ScenarioFlyout onBack={() => undefined} />
        </AppDataProvider>
      );
    }
    render(<Harness />);
    await userEvent.click(screen.getByRole('button', { name: 'load' }));
    expect(screen.getByRole('region', { name: 'Pricing alternatives' })).toBeInTheDocument();
    expect(hookErrors()).toHaveLength(0);
  });
});
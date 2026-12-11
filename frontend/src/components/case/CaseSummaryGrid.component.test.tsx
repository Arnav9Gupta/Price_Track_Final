import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { CaseSummaryGrid } from './CaseSummaryGrid';
import { AppDataProvider, type AppDataContextValue } from '../../context/AppDataContext';
import { defaultUiState } from '../../state/defaultUi';
import { seedMinimalCase } from '../../test/seedMinimalCase';
import { CASE_SUMMARY_COLLAPSED_FIELD_COUNT } from '../opportunity/roleWorkspaceUi';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

function wrap(uiPatch: Partial<AppDataContextValue['ui']>, setUi = vi.fn()) {
  const { c, v, user, db } = seedMinimalCase();
  const value: AppDataContextValue = {
    mode: 'live',
    db,
    ui: { ...defaultUiState(), ...uiPatch },
    user,
    persist: () => undefined,
    setUi,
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
  return (
    <AppDataProvider value={value}>
      <CaseSummaryGrid c={c} v={v} />
    </AppDataProvider>
  );
}

describe('CaseSummaryGrid collapsed state', () => {
  it('marks section collapsed and exposes expand control', async () => {
    const setUi = vi.fn();
    render(wrap({ summaryCollapsed: true }, setUi));
    const section = document.getElementById('sec-sum');
    expect(section?.className).toContain('is-collapsed');
    expect(screen.getByRole('button', { name: /Expand details/i })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: /Expand details/i }));
    expect(setUi).toHaveBeenCalled();
  });

  it('uses four-field collapsed contract in stylesheet', () => {
    const css = readFileSync(resolve(__dirname, '../../styles/prototype.css'), 'utf8');
    expect(CASE_SUMMARY_COLLAPSED_FIELD_COUNT).toBe(4);
    expect(css).toContain(
      '.engagement-summary.compact-summary.is-collapsed .summary-grid.engagement-overview .summary-cell:nth-child(n+5)',
    );
  });
});
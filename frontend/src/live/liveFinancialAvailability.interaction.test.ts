import { describe, expect, it } from 'vitest';
import { parseLiveFinancial } from './liveFinancial';
import {
  calculationBlocked,
  hasCompleteProvisionalTotals,
  officialQuoteBlocked,
  provisionalCalculationDisplayable,
} from './liveFinancialAvailability';
import { resolveLiveWorkspaceFinancialDisplay } from './liveWorkspaceFinancialDisplay';
import { LIVE_PT5A_BLOCKED_PROVISIONAL_FIXTURE } from './liveFinancialFixtures';
import { seedMinimalCase } from '../test/seedMinimalCase';

describe('live financial availability', () => {
  it('treats quote-only blockers as displayable provisional calculations', () => {
    const fin = parseLiveFinancial(LIVE_PT5A_BLOCKED_PROVISIONAL_FIXTURE);
    expect(fin).not.toBeNull();
    expect(hasCompleteProvisionalTotals(fin!)).toBe(true);
    expect(calculationBlocked(fin!)).toBe(false);
    expect(officialQuoteBlocked(fin!)).toBe(true);
    expect(provisionalCalculationDisplayable(fin)).toBe(true);
  });

  it('rejects genuine calculation blockers', () => {
    const fin = parseLiveFinancial({
      ...LIVE_PT5A_BLOCKED_PROVISIONAL_FIXTURE,
      blockers: ['Missing effective rates for resource abc'],
      provisional_total_cost: null,
    });
    expect(provisionalCalculationDisplayable(fin)).toBe(false);
  });

  it('resolver shows provisional values for PT5A fixture', () => {
    const { user, db } = seedMinimalCase();
    const granted = { ...db, costPerm: { [user.id]: true } };
    const display = resolveLiveWorkspaceFinancialDisplay({
      mode: 'live',
      user,
      db: granted,
      apiFinancial: LIVE_PT5A_BLOCKED_PROVISIONAL_FIXTURE,
    });
    expect(display?.source).toBe('workspace_preview');
    expect(display?.cost).toBe(410258);
    expect(display?.revenue).toBeCloseTo(821495.04, 2);
    expect(display?.costLabel).toBe('$410,258');
    expect(display?.cmLabel).toBe('50%');
    expect(display?.officialQuoteBlocked).toBe(true);
    expect(display?.quoteBlockers.length).toBe(2);
    expect(display?.calculationBlockers).toEqual([]);
  });
});
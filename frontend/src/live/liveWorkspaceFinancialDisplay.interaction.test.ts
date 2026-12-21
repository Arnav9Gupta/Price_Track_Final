import { describe, expect, it } from 'vitest';
import { resolveLiveWorkspaceFinancialDisplay } from './liveWorkspaceFinancialDisplay';
import { seedMinimalCase } from '../test/seedMinimalCase';
import type { DemoUser } from '../domain/types';

const preview = {
  status: 'ok',
  blockers: [],
  warnings: [],
  provisional_total_cost: '410258',
  provisional_total_revenue: '821495',
  provisional_overall_cm_pct: '0.5006',
  provisional_bench_cost: '19536',
  saved_additional_cost: '2',
  provisional_regions: {
    Onshore: { resource_cost: '84480' },
    Offshore: { resource_cost: '306240' },
  },
};

describe('authoritative Live financial display', () => {
  it('uses backend cost and CM for the current workspace preview', () => {
    const { user, db } = seedMinimalCase();
    const granted = { ...db, costPerm: { [user.id]: true } };
    const display = resolveLiveWorkspaceFinancialDisplay({
      mode: 'live',
      user,
      db: granted,
      apiFinancial: preview,
    });
    expect(display?.source).toBe('workspace_preview');
    expect(display?.cost).toBe(410258);
    expect(display?.revenue).toBe(821495);
    expect(display?.costLabel).toBe('$410,258');
    expect(display?.cmLabel).toBe('50%');
    expect(display?.additionalCost).toBe(2);
  });

  it('agrees for two identities with financial permission', () => {
    const { user, db } = seedMinimalCase();
    const granted = { ...db, costPerm: { [user.id]: true, priya: true } };
    const other = { ...user, id: 'priya' } as DemoUser;
    const a = resolveLiveWorkspaceFinancialDisplay({
      mode: 'live',
      user,
      db: granted,
      apiFinancial: preview,
    });
    const b = resolveLiveWorkspaceFinancialDisplay({
      mode: 'live',
      user: other,
      db: granted,
      apiFinancial: preview,
    });
    expect(a?.costLabel).toBe(b?.costLabel);
    expect(a?.cmLabel).toBe(b?.cmLabel);
    expect(a?.revenueLabel).toBe(b?.revenueLabel);
  });

  it('does not fall back to client totals when backend is blocked', () => {
    const { user, db } = seedMinimalCase();
    const granted = { ...db, costPerm: { [user.id]: true } };
    const display = resolveLiveWorkspaceFinancialDisplay({
      mode: 'live',
      user,
      db: granted,
      apiFinancial: { status: 'blocked', blockers: ['Incomplete inputs'], warnings: [] },
    });
    expect(display?.source).toBe('blocked');
    expect(display?.cost).toBeNull();
    expect(display?.costLabel).toBe('Unavailable');
    expect(display?.cmLabel).toBe('Unavailable');
  });

  it('enforces financial permission restrictions', () => {
    const { user, db } = seedMinimalCase();
    const hr = { ...user, id: 'hr', cls: 'hr' } as DemoUser;
    const display = resolveLiveWorkspaceFinancialDisplay({
      mode: 'live',
      user: hr,
      db,
      apiFinancial: {
        ...preview,
        blockers: ['financial permission denied'],
      },
    });
    expect(display?.source).toBe('restricted');
    expect(display?.costLabel).toBe('Restricted');
    expect(display?.cmLabel).toBe('Restricted');
  });

  it('leaves Preview mode to client totals', () => {
    const { user, db } = seedMinimalCase();
    expect(
      resolveLiveWorkspaceFinancialDisplay({
        mode: 'preview',
        user,
        db,
        apiFinancial: preview,
      }),
    ).toBeNull();
  });
});

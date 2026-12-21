import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { FinancialSummary } from './FinancialSummary';
import { seedMinimalCase } from '../../test/seedMinimalCase';

describe('FinancialSummary approved quote', () => {
  it('shows captured approved quote instead of working-draft revenue', () => {
    const { c, v, work, user, db } = seedMinimalCase();
    render(
      <FinancialSummary
        c={c}
        v={v}
        work={work}
        user={user}
        db={db}
        editable={false}
        mode="live"
        approvedQuote={686_545}
        onBench={() => undefined}
      />,
    );
    expect(screen.getByText(/\$686,545/)).toBeInTheDocument();
  });

  it('uses authoritative backend cost and CM for Live cards', () => {
    const { c, v, work, user, db } = seedMinimalCase();
    const granted = { ...db, costPerm: { [user.id]: true } };
    render(
      <FinancialSummary
        c={c}
        v={{ ...v, bench: 5 }}
        work={{ ...work, bench: 5 }}
        user={user}
        db={granted}
        editable
        mode="live"
        apiFinancial={{
          status: 'ok',
          blockers: [],
          warnings: [],
          provisional_total_cost: '410258',
          provisional_total_revenue: '821495',
          provisional_overall_cm_pct: '0.5006',
          saved_additional_cost: '2',
        }}
        savedFinancial={{
          status: 'ok',
          blockers: [],
          provisional_overall_cm_pct: '0.5006',
          provisional_total_revenue: '821495',
        }}
        onBench={() => undefined}
      />,
    );
    expect(screen.getAllByText('$410,258').length).toBeGreaterThan(0);
    expect(screen.getAllByText('50%').length).toBeGreaterThan(1);
    expect((screen.getByLabelText('Bench loading %') as HTMLInputElement).value).toBe('5');
  });

  it('does not overwrite Saved Calculation from staged preview', () => {
    const { c, v, work, user, db } = seedMinimalCase();
    const granted = { ...db, costPerm: { [user.id]: true } };
    render(
      <FinancialSummary
        c={c}
        v={v}
        work={work}
        user={user}
        db={granted}
        editable
        mode="live"
        apiFinancial={{
          status: 'ok',
          blockers: [],
          provisional_overall_cm_pct: '0.40',
          provisional_total_revenue: '100',
        }}
        savedFinancial={{
          status: 'ok',
          blockers: [],
          provisional_overall_cm_pct: '0.5006',
          provisional_total_revenue: '821495',
        }}
        draftSavedAt="2026-01-01T00:00:00Z"
        onBench={() => undefined}
      />,
    );
    expect(screen.getByText(/Saved Calculation/i).parentElement?.textContent).toMatch(/50%/);
  });
});
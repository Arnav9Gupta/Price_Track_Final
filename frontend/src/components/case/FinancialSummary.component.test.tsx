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
        onOpenSimulation={() => undefined}
      />,
    );
    expect(screen.getByText(/\$686,545/)).toBeInTheDocument();
  });
});
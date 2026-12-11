import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { displayCatalogItemName } from '../../domain/displayText';
import { esc } from '../../domain/format';
import { seedMinimalCase } from '../../test/seedMinimalCase';
import { PricingApprovalReviewPage } from './PricingApprovalReviewPage';

describe('Additional Costs display labels', () => {
  it('decode catalog names without re-escaping ampersands', () => {
    expect(displayCatalogItemName('Billing &amp; Invoicing Costs')).toBe('Billing & Invoicing Costs');
    expect(esc(displayCatalogItemName('Billing &amp; Invoicing Costs'))).toBe('Billing &amp; Invoicing Costs');
  });
});

describe('PricingApprovalReviewPage Additional Costs row', () => {
  it('renders decoded billing label in read-only table', async () => {
    const { c, v, work, user, db } = seedMinimalCase();
    work.odc = [
      {
        item: 'Billing &amp; Invoicing Costs',
        quantity: '1',
        unitCost: '3',
        months: '1',
        notes: '',
      },
    ];
    render(
      <PricingApprovalReviewPage
        c={c}
        v={v}
        work={work}
        user={{ ...user, id: 'neha', cls: 'rev', role: 'BU Head', name: 'Neha Kapoor' }}
        db={db}
        mode="preview"
        liveCaseBundle={null}
        sessionUserId={null}
        onBack={() => undefined}
        onClose={() => undefined}
        onDecide={() => undefined}
      />,
    );
    await userEvent.click(screen.getByRole('button', { name: /Additional Costs/i }));
    expect(screen.getByText('Billing & Invoicing Costs')).toBeInTheDocument();
    expect(screen.queryByText('Billing &amp; Invoicing Costs')).not.toBeInTheDocument();
  });
});
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { displayCatalogItemName } from '../../domain/displayText';
import { esc } from '../../domain/format';
import { seedMinimalCase } from '../../test/seedMinimalCase';
import { PricingApprovalReviewPage } from './PricingApprovalReviewPage';

describe('Additional Costs compact table CSS', () => {
  it('scopes read-only table to ~600px with fixed 70/30 columns', () => {
    const css = readFileSync(resolve(__dirname, '../../styles/prototype.css'), 'utf8');
    expect(css).toContain('table.role-opp-additional-costs-table');
    expect(css).toContain('width:min(600px,100%)');
    expect(css).toContain('table-layout:fixed!important');
    expect(css).toContain('col.col-description{width:70%}');
    expect(css).toContain('col.col-amount{width:30%}');
    const page = readFileSync(resolve(__dirname, 'PricingApprovalReviewPage.tsx'), 'utf8');
    expect(page).toContain("compactTable ? 'role-opp-additional-costs-table' : 'tw'");
    expect(page).not.toContain("'tw role-opp-additional-costs-table'");
  });
});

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
        onSubmitDecision={async () => undefined}
      />,
    );
    await userEvent.click(screen.getByRole('button', { name: /Additional Costs/i }));
    expect(screen.getByText('Billing & Invoicing Costs')).toBeInTheDocument();
    expect(screen.queryByText('Billing &amp; Invoicing Costs')).not.toBeInTheDocument();
  });
});
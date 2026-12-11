import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { USERS } from '../../domain/constants';
import { canCollapseFinancialSummary } from '../opportunity/roleWorkspaceUi';

const byId = (id: string) => USERS.find((u) => u.id === id)!;
const overlay = readFileSync(resolve(__dirname, 'CaseOverlay.tsx'), 'utf8');

describe('Financial Summary collapse (manage pricing identities)', () => {
  it('enables collapse only for Tech COE, Client Partner and Admin', () => {
    expect(canCollapseFinancialSummary(byId('aarav'))).toBe(true);
    expect(canCollapseFinancialSummary(byId('priya'))).toBe(true);
    expect(canCollapseFinancialSummary(byId('asha'))).toBe(true);
    expect(canCollapseFinancialSummary(byId('neha'))).toBe(false);
    expect(canCollapseFinancialSummary(byId('evpfinance'))).toBe(false);
  });

  it('wires CaseOverlay header toggle without unmounting values on expand', () => {
    expect(overlay).toContain('financialSummaryCollapsed');
    expect(overlay).toContain('canCollapseFinancialSummary');
    expect(overlay).toContain('Collapse details');
    expect(overlay).toContain('!ui.financialSummaryCollapsed');
  });
});
import type { DemoUser } from './types';

export const HPM = 160;
/** Annualized hours for Live CTC (160 × 12). */
export const ANNUAL_HOURS = 1920;
export const EXPS = ['0–2 yrs', '3–5 yrs', '6–9 yrs', '10+ yrs'] as const;

export const CATS: Record<string, string[]> = {
  Analytics: ['Analyst', 'Senior Analyst', 'Lead Analyst'],
  'Data Engineering': ['Engineer', 'Senior Engineer', 'Architect'],
  BI: ['BI Developer', 'BI Lead'],
  'AI/ML': ['ML Engineer', 'Data Scientist', 'Principal'],
};

export const STAT = [
  'Requested',
  'In Progress',
  'Submitted for BU Approval',
  'Escalated to Finance — outside this demo',
  'Escalated to CEO — outside this demo',
  'Escalated to Exception — outside this demo',
  'Approved',
  'Agreed',
  'Rework Required',
  'Revision Requested',
];

export const AWAIT = [
  'Submitted for BU Approval',
  'Escalated to Finance — outside this demo',
  'Escalated to CEO — outside this demo',
  'Escalated to Exception — outside this demo',
  'Awaiting Sales Lead Approval',
  'Awaiting EVP Approval',
];

export const STEP_STATUS: Record<string, string> = {
  BU: 'Submitted for BU Approval',
  Finance: 'Escalated to Finance — outside this demo',
  Executive: 'Escalated to CEO — outside this demo',
};

export const USERS: DemoUser[] = [
  { id: 'aarav', name: 'Aarav Rao', role: 'Tech COE', cls: 'est', cost: true },
  { id: 'priya', name: 'Priya Menon', role: 'Client Partner', cls: 'cp', cost: false },
  { id: 'neha', name: 'Neha Kapoor', role: 'BU Head', cls: 'rev', cost: true },
  { id: 'cfo', name: 'Governance viewer', role: 'Governance viewer (read-only)', cls: 'gov', cost: true },
  { id: 'evpfinance', name: 'EVP', role: 'EVP', cls: 'rev', cost: true },
  { id: 'ceo', name: 'CEO', role: 'CEO', cls: 'rev', cost: true },
  { id: 'saleslead', name: 'Sales Lead', role: 'Sales Lead', cls: 'rev', cost: true },
  { id: 'audit', name: 'Audit Viewer', role: 'Audit Viewer (read-only)', cls: 'gov', cost: false },
  { id: 'hr1', name: 'HR SPOC 1', role: 'HR SPOC', cls: 'hr', cost: false },
  { id: 'hr2', name: 'HR SPOC 2', role: 'HR SPOC', cls: 'hr', cost: false },
  { id: 'asha', name: 'Asha Verma', role: 'Admin', cls: 'gov', cost: false },
];

export const COLS = {
  Onshore: [
    ['cat', 'Category'],
    ['role', 'Role'],
    ['exp', 'Experience'],
    ['ppl', 'People'],
    ['mo', 'Months'],
    ['bill', 'Utilization (%)'],
    ['hoursUsed', 'Total Hours Used'],
    ['unused', 'Unused Capacity (%)'],
    ['unusedHrs', 'Unused Hours'],
    ['covered', 'Unused Capacity covered in the project'],
    ['c1', 'Cost $/hr', 1],
    ['ctc', 'Annual CTC ($)', 1],
    ['rph', 'Price $/hr'],
    ['tc', 'Total cost (USD)', 1],
    ['tr', 'Total revenue (USD)'],
    ['notes', 'Notes'],
  ],
  Offshore: [
    ['cat', 'Category'],
    ['role', 'Role'],
    ['exp', 'Experience'],
    ['ppl', 'People'],
    ['mo', 'Months'],
    ['bill', 'Utilization (%)'],
    ['hoursUsed', 'Total Hours Used'],
    ['unused', 'Unused Capacity (%)'],
    ['unusedHrs', 'Unused Hours'],
    ['covered', 'Unused Capacity covered in the project'],
    ['rph', 'Cost $/hr', 1],
    ['ctc', 'Annual CTC ($)', 1],
    ['c1', 'Price $/hr'],
    ['tc', 'Total cost (USD)', 1],
    ['tr', 'Total revenue (USD)'],
    ['notes', 'Notes'],
  ],
} as const;

export const ODC_ITEMS = [
  'Leadership Oversight',
  'Cost Allocations',
  'Organization-Wide Costs',
  'Billing & Invoicing Costs',
  'Travel',
  'Software/Tools',
  'Product/IP/Setup',
] as const;

export const VALUE_POLICY = {
  onshoreCM: 0.5,
  offshoreCM: 0.5,
  onshoreExpectedGM: 0.35,
  offshoreExpectedGM: 0.4,
};

export const TYPES = ['Renewal', 'New Business · Existing customer', 'New Business · New customer'] as const;

export const TBC = '(TBC — demonstration only)';

export const USER_SCOPE: Record<DemoUser['cls'], string> = {
  est: 'Assigned cases; editable draft',
  cp: 'Owned opportunities; read-only',
  rev: 'Assigned BU review tasks',
  gov: 'All cases; read-only',
  hr: 'Assigned HR requests',
};

export const BASE_TS = Date.parse('2026-11-17T09:00:00Z');
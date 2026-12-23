import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { seedMinimalCase } from '../../test/seedMinimalCase';
import { EmployeeCostRequestPage } from './EmployeeCostRequestPage';

vi.mock('../../services/liveApiAdapter', () => ({
  fetchHrEmployeeCostWorkspace: vi.fn(),
  postHrEmployeeCostSaveDraft: vi.fn(),
  postHrEmployeeCostSubmit: vi.fn(),
}));

import {
  fetchHrEmployeeCostWorkspace,
  postHrEmployeeCostSaveDraft,
  postHrEmployeeCostSubmit,
} from '../../services/liveApiAdapter';

const fetchMock = vi.mocked(fetchHrEmployeeCostWorkspace);
const saveMock = vi.mocked(postHrEmployeeCostSaveDraft);
const submitMock = vi.mocked(postHrEmployeeCostSubmit);

describe('EmployeeCostRequestPage HR workflow', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    fetchMock.mockResolvedValue({
      schema_ok: true,
      has_active_request: true,
      can_edit: true,
      request: {
        status: 'Assigned',
        hr_comments: 'Prior saved note',
        employees: [],
        assigned_hr_spoc: 'HR SPOC 1',
      },
      summary: { requested_employees: 1, details_provided: 0, pending_details: 1 },
      history: [],
    });
    saveMock.mockResolvedValue({ ok: true });
    submitMock.mockResolvedValue({ ok: true });
  });

  it('removes standalone HR comments section', () => {
    const src = readFileSync(resolve(__dirname, 'EmployeeCostRequestPage.tsx'), 'utf8');
    expect(src).not.toContain('role-opp-comments-sec');
    expect(src).not.toContain('HR comments or additional information');
    expect(src).toContain('role-opp-hr-details-sec');
  });

  it('Upload Details opens text modal without file inputs', async () => {
    const user = userEvent.setup();
    const { c, v, user: seedUser, db } = seedMinimalCase();
    const hrUser = { ...seedUser, id: 'hr1', cls: 'hr' as const, name: 'HR SPOC 1', role: 'HR SPOC' };
    render(
      <EmployeeCostRequestPage
        c={c}
        v={v}
        user={hrUser}
        db={db}
        mode="live"
        onBack={() => undefined}
        onClose={() => undefined}
        persist={() => undefined}
      />,
    );
    await screen.findByText('Prior saved note');
    await user.click(screen.getByRole('button', { name: 'Upload Details' }));
    expect(screen.getByRole('heading', { name: 'Upload HR Details' })).toBeInTheDocument();
    expect(screen.queryByLabelText(/file/i)).not.toBeInTheDocument();
    const area = screen.getByLabelText('HR Details');
    expect((area as HTMLTextAreaElement).value).toBe('Prior saved note');
  });

  it('Save Draft persists hr_comments without submit', async () => {
    const user = userEvent.setup();
    const toast = vi.fn();
    const { c, v, user: seedUser, db } = seedMinimalCase();
    const hrUser = { ...seedUser, id: 'hr1', cls: 'hr' as const, name: 'HR SPOC 1', role: 'HR SPOC' };
    render(
      <EmployeeCostRequestPage
        c={c}
        v={v}
        user={hrUser}
        db={db}
        mode="live"
        onBack={() => undefined}
        onClose={() => undefined}
        persist={() => undefined}
        toast={toast}
      />,
    );
    await screen.findByText('Prior saved note');
    await user.click(screen.getByRole('button', { name: 'Save Draft' }));
    await vi.waitFor(() => expect(saveMock).toHaveBeenCalled());
    expect(submitMock).not.toHaveBeenCalled();
    expect(toast).toHaveBeenCalledWith('HR draft saved');
  });
});
import type { ReactNode } from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { ProfileMenu } from './ProfileMenu';
import { AppDataProvider, type AppDataContextValue } from '../../context/AppDataContext';
import { defaultUiState } from '../../state/defaultUi';
import { USERS } from '../../domain/constants';

function wrap(ui: ReactNode, patch: Partial<AppDataContextValue> = {}) {
  const user = USERS.find((u) => u.id === 'neha') ?? USERS[0];
  const value: AppDataContextValue = {
    mode: 'live',
    db: {
      cases: [],
      notifs: [
        {
          id: 'n1',
          to: 'user-uuid-1',
          txt: 'PC-10: Awaiting Sales Lead Approval',
          caseId: 'case-1',
          anchor: 'sec-rev',
          ts: '2026-01-02T00:00:00Z',
          read: false,
        },
      ],
      costPerm: {},
      policy: { v: 1, cm: 0.5 },
      adminLog: [],
      importLog: [],
    },
    ui: { ...defaultUiState, uid: user.id, menu: 'bell' as const },
    user,
    persist: () => undefined,
    setUi: () => undefined,
    setDb: () => undefined,
    toast: () => undefined,
    resetAll: () => undefined,
    openCase: vi.fn(),
    closeCase: () => undefined,
    pushNav: () => undefined,
    deckBack: () => undefined,
    ask: async () => 'n',
    resolveDialog: () => undefined,
    liveSessionUserId: 'user-uuid-1',
    markNotificationRead: vi.fn().mockResolvedValue(undefined),
    ...patch,
  };
  return <AppDataProvider value={value}>{ui}</AppDataProvider>;
}

describe('ProfileMenu notification bell', () => {
  it('shows unread marker and hides other users notifications', () => {
    const user = USERS.find((u) => u.id === 'neha') ?? USERS[0];
    render(
      wrap(<ProfileMenu />, {
        liveSessionUserId: 'user-uuid-1',
        db: {
          cases: [],
          notifs: [
            {
              id: 'n1',
              to: 'user-uuid-1',
              txt: 'Unread',
              caseId: 'case-1',
              anchor: 'sec-rev',
              ts: '2026-01-02T00:00:00Z',
              read: false,
            },
            {
              id: 'n2',
              to: 'other-user',
              txt: 'Foreign',
              caseId: 'case-2',
              anchor: 'sec-rev',
              ts: '2026-01-01T00:00:00Z',
              read: false,
            },
          ],
          costPerm: {},
          policy: { v: 1, cm: 0.5 },
          adminLog: [],
          importLog: [],
        },
        ui: { ...defaultUiState, uid: user.id, menu: 'bell' as const },
      }),
    );
    expect(screen.getByText(/● Unread/)).toBeInTheDocument();
    expect(screen.queryByText(/Foreign/)).not.toBeInTheDocument();
  });

  it('lists only inbox for active session user and marks read on click', async () => {
    const user = userEvent.setup();
    const markRead = vi.fn().mockResolvedValue(undefined);
    const openCase = vi.fn();
    render(wrap(<ProfileMenu />, { markNotificationRead: markRead, openCase }));
    expect(screen.getByText(/PC-10: Awaiting Sales Lead Approval/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /PC-10/i }));
    expect(markRead).toHaveBeenCalledWith('n1');
    expect(openCase).toHaveBeenCalledWith('case-1', 'sec-rev');
  });
});
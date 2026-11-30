import { USERS } from '../domain/constants';
import type { DemoUser } from '../domain/types';

/** Nine PriceTrack_Dev development identities — must match backend policy roster. */
export const LOCAL_DEV_PERSONAS = [
  { email: 'aarav.rao@example.com', name: 'Aarav Rao', role: 'Tech COE' },
  { email: 'priya.menon@example.com', name: 'Priya Menon', role: 'Client Partner' },
  { email: 'neha.kapoor@example.com', name: 'Neha Kapoor', role: 'BU Head' },
  { email: 'evp@example.com', name: 'EVP', role: 'EVP' },
  { email: 'ceo@example.com', name: 'CEO', role: 'CEO' },
  { email: 'sales.lead@example.com', name: 'Sales Lead', role: 'Sales Lead' },
  { email: 'hr.spoc1@example.com', name: 'HR SPOC 1', role: 'HR SPOC' },
  { email: 'hr.spoc2@example.com', name: 'HR SPOC 2', role: 'HR SPOC' },
  { email: 'asha.verma@example.com', name: 'Asha Verma', role: 'Admin' },
] as const;

/** Maps dev login emails to preview RBAC user ids (UI-only; permissions enforced by FastAPI). */
export const LOCAL_DEV_PERSONA_UID: Record<string, string> = {
  'aarav.rao@example.com': 'aarav',
  'priya.menon@example.com': 'priya',
  'neha.kapoor@example.com': 'neha',
  'evp@example.com': 'evpfinance',
  'ceo@example.com': 'ceo',
  'sales.lead@example.com': 'saleslead',
  'hr.spoc1@example.com': 'hr1',
  'hr.spoc2@example.com': 'hr2',
  'asha.verma@example.com': 'asha',
};

export function personaUidForEmail(email: string | undefined | null): string | undefined {
  if (typeof email !== 'string' || !email.trim()) return undefined;
  return LOCAL_DEV_PERSONA_UID[email.trim().toLowerCase()];
}

export function demoUserForSessionEmail(email: string, sqlUserId?: string): DemoUser {
  const safeEmail = typeof email === 'string' ? email.trim() : '';
  const uid = personaUidForEmail(safeEmail);
  const fromRoster = uid ? USERS.find((u) => u.id === uid) : undefined;
  const persona = LOCAL_DEV_PERSONAS.find((p) => p.email.toLowerCase() === safeEmail.toLowerCase());
  if (fromRoster) {
    return {
      ...fromRoster,
      name: persona?.name ?? fromRoster.name,
      role: persona?.role ?? fromRoster.role,
    };
  }
  return {
    id: sqlUserId || 'authenticated',
    name: persona?.name ?? (safeEmail || 'Signed-in user'),
    role: persona?.role ?? 'Signed in · FastAPI session',
    cls: 'est',
    cost: true,
  };
}
import type { LiveSessionInfo, PersonaSwitchResult } from '../services/liveApiAdapter';

export class PersonaAuthParseError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'PersonaAuthParseError';
  }
}

export function requireNonEmptyString(value: unknown, field: string): string {
  if (typeof value !== 'string') {
    throw new PersonaAuthParseError(`Malformed auth response: missing or invalid ${field}`);
  }
  const trimmed = value.trim();
  if (!trimmed) {
    throw new PersonaAuthParseError(`Malformed auth response: empty ${field}`);
  }
  return trimmed;
}

export function normalizePersonaEmail(value: unknown): string {
  return requireNonEmptyString(value, 'email').toLowerCase();
}

export function optionalNonEmptyString(value: unknown): string | undefined {
  if (value == null) return undefined;
  if (typeof value !== 'string') return undefined;
  const trimmed = value.trim();
  return trimmed || undefined;
}

/** Parse POST /auth/persona JSON (active persona fields only). */
export function parsePersonaSwitchResponse(body: unknown): PersonaSwitchResult {
  if (!body || typeof body !== 'object') {
    throw new PersonaAuthParseError('Malformed persona switch response');
  }
  const row = body as Record<string, unknown>;
  return {
    email: normalizePersonaEmail(row.email),
    user_id: requireNonEmptyString(row.user_id, 'user_id'),
    actor_user_id: optionalNonEmptyString(row.actor_user_id),
  };
}

/** Parse GET /auth/session JSON; returns null if active persona fields are incomplete. */
export function activePersonaFromSessionBody(session: LiveSessionInfo | null | undefined): {
  email: string;
  user_id: string;
} | null {
  if (!session) return null;
  const email = optionalNonEmptyString(session.email)?.toLowerCase();
  const user_id = optionalNonEmptyString(session.user_id);
  if (!email || !user_id) return null;
  return { email, user_id };
}

export function parseSessionResponse(body: unknown): LiveSessionInfo {
  if (!body || typeof body !== 'object') {
    throw new PersonaAuthParseError('Malformed session response');
  }
  const row = body as Record<string, unknown>;
  return {
    csrf_token: requireNonEmptyString(row.csrf_token, 'csrf_token'),
    email: optionalNonEmptyString(row.email),
    user_id: optionalNonEmptyString(row.user_id),
    actor_user_id: optionalNonEmptyString(row.actor_user_id),
    expires_at: typeof row.expires_at === 'number' ? row.expires_at : undefined,
    financial_permission: row.financial_permission === true,
  };
}
import { newRowId } from '../domain/format';
import { LOCAL_DEV_PERSONAS } from './localDevPersonas';
import type { AppDatabase, Notification, PricingCase } from '../domain/types';

export type LowCmEscalationPayload = {
  title: string;
  message: string;
  recipient_display_name: string;
  dedupe_key: string;
  overall_cm_pct?: string | null;
  case_id: string;
  navigation_anchor?: string;
  email_delivery?: string;
};

const seenEscalationKeys = new Set<string>();

export const EVP_DEMO_PERSONA_NAME =
  LOCAL_DEV_PERSONAS.find((p) => p.email === 'evp@example.com')?.name ?? 'EVP';

export function lowCmEscalationDedupeSeen(key: string): boolean {
  return seenEscalationKeys.has(key);
}

export function recordLowCmEscalationClient(key: string): boolean {
  if (seenEscalationKeys.has(key)) return false;
  seenEscalationKeys.add(key);
  return true;
}

/** @internal */
export function resetLowCmEscalationDedupeForTests(): void {
  seenEscalationKeys.clear();
}

export function buildLowCmNotificationText(payload: LowCmEscalationPayload): string {
  const title = payload.title?.trim() || 'Low Contribution Margin — Pricing Submission';
  const body = payload.message?.trim();
  return body ? `${title}: ${body}` : title;
}

export function applyLowCmEscalationToDb(
  db: AppDatabase,
  c: PricingCase,
  payload: LowCmEscalationPayload,
): Notification | null {
  if (!recordLowCmEscalationClient(payload.dedupe_key)) return null;
  const notif: Notification = {
    id: newRowId(),
    to: payload.recipient_display_name || EVP_DEMO_PERSONA_NAME,
    txt: buildLowCmNotificationText(payload),
    caseId: c.id,
    anchor: payload.navigation_anchor || 'sec-fin',
    ts: new Date().toISOString(),
    read: false,
  };
  db.notifs.unshift(notif);
  return notif;
}
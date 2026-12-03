import type { Notification } from '../domain/types';
import { EVP_DEMO_PERSONA_NAME } from './liveLowCmSubmit';

type InboxRow = {
  id?: string;
  case_id?: string | null;
  title?: string | null;
  body?: string | null;
  created_at?: string | null;
  read_at?: string | null;
};

export function mapInboxNotifications(rows: unknown[] | null | undefined): Notification[] {
  if (!Array.isArray(rows)) return [];
  return rows.map((raw) => {
    const r = raw as InboxRow;
    const title = r.title?.trim() || 'Notification';
    const body = r.body?.trim();
    return {
      id: r.id || crypto.randomUUID(),
      to: EVP_DEMO_PERSONA_NAME,
      txt: body ? `${title}: ${body}` : title,
      caseId: r.case_id || '',
      anchor: 'sec-fin',
      ts: r.created_at || new Date().toISOString(),
      read: Boolean(r.read_at),
    };
  });
}
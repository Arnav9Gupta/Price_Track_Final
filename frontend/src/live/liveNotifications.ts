import type { Notification } from '../domain/types';

type InboxRow = {
  id?: string;
  case_id?: string | null;
  version_id?: string | null;
  title?: string | null;
  body?: string | null;
  created_at?: string | null;
  read_at?: string | null;
  event_type?: string | null;
  navigation_anchor?: string | null;
  dedupe_key?: string | null;
};

export function mapInboxNotifications(
  rows: unknown[] | null | undefined,
  recipientKey: string,
): Notification[] {
  if (!Array.isArray(rows)) return [];
  return rows.map((raw) => {
    const r = raw as InboxRow;
    const title = r.title?.trim() || 'Notification';
    const body = r.body?.trim() || title;
    const anchor = r.navigation_anchor?.trim() || 'sec-rev';
    return {
      id: r.id || crypto.randomUUID(),
      to: recipientKey,
      txt: body,
      caseId: r.case_id || '',
      anchor,
      ts: r.created_at || new Date().toISOString(),
      read: Boolean(r.read_at),
      eventType: r.event_type ?? undefined,
      versionId: r.version_id ?? undefined,
    };
  });
}
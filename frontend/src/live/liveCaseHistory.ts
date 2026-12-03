import type { VersionApprovalDetail } from './liveApprovalByVersion';

export type HistoryRow = {
  ts: string;
  who: string;
  role?: string;
  type: string;
  txt: string;
  v?: string;
};

function roleLabel(key: string | null | undefined): string | undefined {
  if (!key) return undefined;
  const rk = key.trim().toLowerCase().replace(/ /g, '_');
  if (rk === 'bu_head' || rk === 'buhead' || rk === 'bu') return 'BU Head';
  if (rk === 'sales_lead' || rk === 'saleslead' || rk === 'sales') return 'Sales Lead';
  if (rk === 'evp') return 'EVP';
  return key;
}

function parseDetails(raw: unknown): Record<string, unknown> {
  if (raw == null || raw === '') return {};
  if (typeof raw === 'object') return raw as Record<string, unknown>;
  try {
    return JSON.parse(String(raw)) as Record<string, unknown>;
  } catch {
    return {};
  }
}

function versionTag(details: Record<string, unknown>): string | undefined {
  const versionNum =
    details.version_number ??
    details.logical_version_number ??
    details.source_version_number ??
    details.approved_quote_version_number;
  return versionNum != null && Number.isFinite(Number(versionNum)) ? `V${versionNum}` : undefined;
}

function pushRow(
  rows: HistoryRow[],
  row: HistoryRow,
) {
  if (!row.ts) return;
  rows.push(row);
}

function approvalSubmitLabels(
  details: Record<string, unknown>,
  version: string | undefined,
): Pick<HistoryRow, 'type' | 'txt' | 'v'>[] {
  const out: Pick<HistoryRow, 'type' | 'txt' | 'v'>[] = [];
  const vn = details.version_number != null ? Number(details.version_number) : NaN;
  const submitTxt =
    Number.isFinite(vn) && vn > 1 ? 'Revised version submitted' : 'Pricing version submitted';
  out.push({ type: 'ApprovalSubmitted', txt: submitTxt, v: version });
  if (details.initial_route || details.workflow_status) {
    out.push({ type: 'ApprovalRouteInitialized', txt: 'Approval route initialized', v: version });
  }
  return out;
}

export function rowsFromCaseEvents(
  events: {
    event_type?: string;
    occurred_at?: string;
    actor_display_name?: string;
    details_json?: string | Record<string, unknown>;
  }[],
  options?: { omitDecisionEvents?: boolean },
): HistoryRow[] {
  const out: HistoryRow[] = [];
  for (const ev of events) {
    if (options?.omitDecisionEvents && ev.event_type === 'ApprovalDecisionRecorded') {
      continue;
    }
    const details = parseDetails(ev.details_json);
    const version = versionTag(details);
    const who = ev.actor_display_name ?? 'System';
    const role = roleLabel(
      details.reviewer_role_key != null ? String(details.reviewer_role_key) : undefined,
    );
    const base: Omit<HistoryRow, 'txt' | 'type'> = {
      ts: ev.occurred_at ?? '',
      who,
      role,
      v: version,
    };

    switch (ev.event_type) {
      case 'PricingCaseCreated':
        pushRow(out, { ...base, type: ev.event_type, txt: 'Pricing case created' });
        break;
      case 'InitialWorkingDraftCreated':
        pushRow(out, { ...base, type: ev.event_type, txt: 'Initial draft created' });
        break;
      case 'DraftSaved':
        pushRow(out, { ...base, type: ev.event_type, txt: 'Resource changes saved' });
        break;
      case 'AdditionalCostsSaved':
        pushRow(out, { ...base, type: ev.event_type, txt: 'Additional Costs saved' });
        break;
      case 'DraftRevisionSaved':
        pushRow(out, { ...base, type: ev.event_type, txt: 'Draft revision saved' });
        break;
      case 'ScenarioCreated':
        pushRow(out, { ...base, type: ev.event_type, txt: 'Scenario created' });
        break;
      case 'ScenarioSaved':
        pushRow(out, { ...base, type: ev.event_type, txt: 'Scenario saved' });
        break;
      case 'ScenarioApplied':
        pushRow(out, { ...base, type: ev.event_type, txt: 'Scenario applied and committed' });
        break;
      case 'RevisedDraftCreated': {
        const logical = details.logical_version_number;
        const src = details.source_version_number;
        const txt =
          logical != null && src != null ? `Revised draft V${logical} created from V${src}` : 'Revised draft created';
        pushRow(out, { ...base, type: ev.event_type, txt, v: logical != null ? `V${logical}` : version });
        break;
      }
      case 'ApprovalSubmitted': {
        for (const row of approvalSubmitLabels(details, version)) {
          pushRow(out, { ...row, ts: base.ts, who: base.who, role: base.role });
        }
        break;
      }
      case 'ApprovalDecisionRecorded': {
        const decision = details.decision ? String(details.decision) : '';
        const comment = (details.comments ?? '').toString().trim();
        if (decision === 'Approved' && details.workflow_status === 'Approved') {
          pushRow(out, {
            ...base,
            type: 'FinalApprovalCompleted',
            txt: 'Final approval completed',
          });
        } else if (decision === 'Approved') {
          pushRow(out, {
            ...base,
            type: 'ReviewerApproved',
            txt: comment ? `Reviewer approved: ${comment}` : 'Reviewer approved',
          });
          if (
            details.workflow_status &&
            String(details.workflow_status).startsWith('Awaiting')
          ) {
            pushRow(out, {
              ...base,
              type: 'ApprovalForwarded',
              txt: 'Forwarded to next reviewer',
            });
          }
        } else if (decision === 'Request Changes' || decision === 'Returned') {
          pushRow(out, {
            ...base,
            type: 'ReturnedForRework',
            txt: comment ? `Returned for rework: ${comment}` : 'Returned for rework',
          });
        } else if (details.workflow_status) {
          pushRow(out, {
            ...base,
            type: ev.event_type,
            txt: String(details.workflow_status),
          });
        }
        break;
      }
      case 'ApprovedQuoteRecorded': {
        const rev = details.total_revenue != null ? String(details.total_revenue) : '';
        pushRow(out, {
          ...base,
          type: ev.event_type,
          txt: rev ? `Approved Quote recorded (${rev})` : 'Approved Quote recorded',
        });
        break;
      }
      default:
        pushRow(out, {
          ...base,
          type: ev.event_type ?? 'Event',
          txt: ev.event_type ?? 'Activity',
        });
    }
  }
  return out;
}

export function rowsFromApprovalDetails(
  byVersion: Record<number, VersionApprovalDetail | null | undefined>,
): HistoryRow[] {
  const rows: HistoryRow[] = [];
  for (const [n, detail] of Object.entries(byVersion)) {
    if (!detail?.decisions?.length) continue;
    const version = Number(n);
    const steps = (detail.steps ?? []) as { step_id?: string; reviewer_role_key?: string }[];
    const stepRole = (stepId: string | undefined) => {
      const hit = steps.find((s) => String(s.step_id) === String(stepId));
      return roleLabel(hit?.reviewer_role_key);
    };
    const reqStatus = detail.request?.status;
    for (const d of detail.decisions as {
      decision?: string;
      comments?: string | null;
      decided_at?: string | null;
      actor_display_name?: string | null;
      step_id?: string;
    }[]) {
      if (!d.decided_at) continue;
      const role = stepRole(d.step_id);
      const comment = (d.comments ?? '').trim();
      if (d.decision === 'Approved') {
        const isFinal = reqStatus === 'Approved';
        rows.push({
          ts: d.decided_at,
          who: d.actor_display_name ?? 'Reviewer',
          role,
          type: isFinal ? 'FinalApprovalCompleted' : 'ReviewerApproved',
          txt: isFinal
            ? 'Final approval completed'
            : comment
              ? `Reviewer approved: ${comment}`
              : 'Reviewer approved',
          v: `V${version}`,
        });
      } else if (d.decision === 'Request Changes' || d.decision === 'Returned') {
        rows.push({
          ts: d.decided_at,
          who: d.actor_display_name ?? 'Reviewer',
          role,
          type: 'ReturnedForRework',
          txt: comment ? `Returned for rework: ${comment}` : 'Returned for rework',
          v: `V${version}`,
        });
      }
    }
  }
  return rows;
}

export function rowsFromApprovedVersions(
  versions: { n: number; state: string; ts: string; by: string }[],
  quotes: { by_version_number?: Record<string, string | number | null> } | null | undefined,
  options?: { skipWhenEventPersisted?: boolean },
): HistoryRow[] {
  if (options?.skipWhenEventPersisted) return [];
  if (!quotes?.by_version_number) return [];
  const rows: HistoryRow[] = [];
  for (const v of versions) {
    if (String(v.state) !== 'Approved') continue;
    const raw = quotes.by_version_number[String(v.n)];
    if (raw == null || raw === '') continue;
    rows.push({
      ts: v.ts,
      who: v.by || 'System',
      type: 'ApprovedQuote',
      txt: `Approved Quote recorded (${raw})`,
      v: `V${v.n}`,
    });
  }
  return rows;
}

export function mergeChronologicalHistory(primary: HistoryRow[], extra: HistoryRow[]): HistoryRow[] {
  const seen = new Set<string>();
  const all = [...primary, ...extra].sort((a, b) => b.ts.localeCompare(a.ts));
  return all.filter((row) => {
    const key = `${row.ts}|${row.type}|${row.v ?? ''}|${row.txt}`;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}
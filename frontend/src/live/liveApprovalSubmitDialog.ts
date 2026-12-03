import { money, pc } from '../domain/format';
function reviewerLabel(role: string): string {
  const key = role.trim().toLowerCase();
  if (key === 'bu_head' || key === 'bu') return 'BU Head';
  if (key === 'sales_lead' || key === 'sales') return 'Sales Lead';
  if (key === 'evp') return 'EVP';
  return role;
}

type SubmitPreview = {
  case_display_id?: string | null;
  proposal_number?: string | null;
  opportunity_amount?: string | null;
  actual_overall_gm_pct?: string | null;
  overall_cm_pct?: string | null;
  low_cm_warning?: boolean;
  route?: {
    sequence?: { role?: string; sequence_number?: number }[];
  } | null;
  blockers?: string[];
  ready?: boolean;
};

export function submitPreviewDialogHtml(
  c: { opp: string; prop: string; displayId?: string },
  preview: SubmitPreview,
): string {
  const amount = preview.opportunity_amount;
  const gm = preview.actual_overall_gm_pct;
  const roles = (preview.route?.sequence ?? []).map((s) => reviewerLabel(s.role ?? '')).join(' → ');
  const lowCm =
    preview.low_cm_warning && preview.overall_cm_pct
      ? `<br/><span style="color:#b91c1c">Low Overall CM warning (${pc(Number(preview.overall_cm_pct))}) — EVP escalation is recorded separately.</span>`
      : '';
  return [
    `<b>${c.opp}</b>`,
    `Proposal: ${preview.proposal_number ?? c.prop}`,
    `Case: ${preview.case_display_id ?? c.displayId ?? '—'}`,
    `Opportunity Amount: ${amount != null ? money(Number(amount)) : 'Unavailable'}`,
    `Actual Overall GM: ${gm != null ? pc(Number(gm)) : 'Unavailable'}`,
    lowCm,
    roles ? `<br/>Required approvals:<br/><b>${roles}</b>` : '',
  ]
    .filter(Boolean)
    .join('<br/>');
}
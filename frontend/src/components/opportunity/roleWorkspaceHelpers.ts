import { esc, fT } from '../../domain/format';
import type { PricingCase } from '../../domain/types';
import { valueRoleLabel } from '../../domain/valueApproval';
import type { ApprovalRoute } from '../../domain/types';

const NOISE = /loaded from fastapi|case created|readiness|hydrat/i;

export function pricingDeviationRows(c: PricingCase, versionN: number) {
  return (c.ev ?? []).filter((e) => {
    if (e.v && String(e.v).replace(/^V/i, '') !== String(versionN)) return false;
    if (NOISE.test(`${e.type} ${e.txt}`)) return false;
    const t = (e.type || '').toLowerCase();
    return (
      /decision|submitted|cola|exception|negotiat|revision|return|reject|approve|deviation|waiver|hr price|approval/i.test(
        t,
      ) || /returned|rejected|approved|submitted|exception|cola|negotiat/i.test(e.txt || '')
    );
  });
}

export function approvalWorkflowStages(
  c: PricingCase,
  route: ApprovalRoute | null | undefined,
  reviewSubmitted: boolean,
  assignedReviewer: string | null,
) {
  const steps = route?.steps ?? [];
  const activeIdx = steps.findIndex((s) => !s.dec);
  const next =
    activeIdx >= 0 && activeIdx < steps.length - 1
      ? `${valueRoleLabel(steps[activeIdx + 1].role)} · ${steps[activeIdx + 1].who}`
      : activeIdx < 0 && steps.length
        ? 'Approval complete'
        : '—';
  const current =
    assignedReviewer ||
    (activeIdx >= 0 ? `${valueRoleLabel(steps[activeIdx].role)} · ${steps[activeIdx].who}` : null);
  return [
    {
      key: 'coe',
      label: `Tech COE · ${c.est || 'Estimator'}`,
      done: reviewSubmitted,
      current: !reviewSubmitted,
    },
    {
      key: 'current',
      label: current ? `Current · ${current}` : 'Current assigned reviewer',
      done: activeIdx < 0 && reviewSubmitted,
      current: reviewSubmitted && activeIdx >= 0,
    },
    {
      key: 'next',
      label: next.startsWith('—') ? 'Next approval stage' : `Next · ${next}`,
      done: false,
      current: false,
    },
  ];
}

export function formatDeviationLine(e: { ts?: string; type?: string; txt?: string; who?: string }) {
  const ts = e.ts?.trim() ? e.ts : new Date(0).toISOString();
  return `${fT(ts)} · ${esc(e.type || 'Event')} · ${esc(e.who || '—')} — ${esc(e.txt || '')}`;
}
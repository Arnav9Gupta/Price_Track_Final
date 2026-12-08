import { useMemo, useState } from 'react';
import { money, pc, esc, fT } from '../../domain/format';
import { displayMoney, displayPcFraction } from '../../live/liveDisplay';
import { isRenewal } from '../../domain/deckHelpers';
import { latest } from '../../domain/permissions';
import { valueRoleLabel as vaRoleLabel } from '../../domain/valueApproval';
import type { AppDatabase, DemoUser, PricingCase, Version, WorkCopy } from '../../domain/types';
import type { AppDataMode, LiveCaseBundle } from '../../context/AppDataContext';
import type { VersionApprovalDetail } from '../../live/liveApprovalByVersion';
import { routeForVersionDetail } from '../../live/liveApprovalByVersion';
import { liveMyApprovalStep, pendingRequestId } from '../../live/liveApprovalRoute';
import { FinancialSummary } from '../case/FinancialSummary';
import { RenewalWorkspace } from '../case/RenewalWorkspace';
import { CollapsibleSection } from './CollapsibleSection';
import { OpportunityDetailShell } from './OpportunityDetailShell';
import { WorkflowStatusTracker } from './WorkflowStatusTracker';

function pickReviewVersion(
  c: PricingCase,
  detailsByVersion: Record<number, VersionApprovalDetail | null> | null | undefined,
): Version {
  const ordered = [...c.vs].sort((a, b) => b.n - a.n);
  for (const v of ordered) {
    const d = detailsByVersion?.[v.n];
    if (d?.request && ['Pending', 'Approved', 'ChangesRequested'].includes(String(d.request.status ?? ''))) {
      return v;
    }
    if (v.state === 'Submitted' || v.state === 'Approved' || v.state === 'Returned') return v;
  }
  return latest(c);
}

export function PricingApprovalReviewPage({
  c,
  v,
  work,
  user,
  db,
  mode,
  liveCaseBundle,
  sessionUserId,
  onBack,
  onDecide,
}: {
  c: PricingCase;
  v: Version;
  work: WorkCopy;
  user: DemoUser;
  db: AppDatabase;
  mode: AppDataMode;
  liveCaseBundle: LiveCaseBundle | null;
  sessionUserId: string | null | undefined;
  onBack: () => void;
  onDecide: (d: 'Approved' | 'Returned' | 'Rejected', reason: string) => void;
}) {
  const detailsByVersion =
    (liveCaseBundle?.approvalDetailsByVersion as Record<number, VersionApprovalDetail | null> | null) ?? null;
  const reviewV = useMemo(() => pickReviewVersion(c, detailsByVersion), [c, detailsByVersion]);
  const detail = detailsByVersion?.[reviewV.n] ?? null;
  const route = routeForVersionDetail(detail, reviewV.n) ?? reviewV.approvalSnapshot ?? c.route;
  const approvalDetail = detail as Parameters<typeof liveMyApprovalStep>[0];
  const myStep = mode === 'live' ? liveMyApprovalStep(approvalDetail, sessionUserId) : null;
  const canAct =
    mode === 'live'
      ? Boolean(myStep && pendingRequestId(approvalDetail))
      : false;
  const [comments, setComments] = useState('');
  const renewal = isRenewal(c);

  const fin = liveCaseBundle?.financial ?? null;
  const revenue =
    fin?.total_revenue != null
      ? Number(fin.total_revenue)
      : c.quote != null
        ? Number(c.quote)
        : null;
  const cost = fin?.total_cost != null ? Number(fin.total_cost) : null;
  const cm = fin?.contribution_margin_pct != null ? Number(fin.contribution_margin_pct) : null;

  const statusLabel =
    detail?.request?.status === 'Pending'
      ? `V${reviewV.n} · Pending approval`
      : detail?.request?.status
        ? `V${reviewV.n} · ${detail.request.status}`
        : `V${reviewV.n} · ${reviewV.state}`;

  return (
    <OpportunityDetailShell title="Pricing Approval Review" statusLabel={statusLabel} onBack={onBack}>
      <div className="role-opp-meta-grid">
        <MetaField label="Proposal number" value={c.prop || '—'} />
        <MetaField label="Submitted by" value={reviewV.by || c.est || '—'} />
        <MetaField
          label="Assigned reviewer"
          value={route?.steps?.find((s) => !s.dec)?.who ?? (myStep ? user.name : '—')}
        />
      </div>

      <div className="role-opp-summary-row">
        <SummaryCard title="Revenue" value={revenue != null && Number.isFinite(revenue) ? displayMoney(revenue) : '—'} />
        <SummaryCard title="Cost" value={cost != null && Number.isFinite(cost) ? displayMoney(cost) : '—'} />
        <SummaryCard title="CM %" value={cm != null && Number.isFinite(cm) ? displayPcFraction(cm) : '—'} />
      </div>

      {route ? (
        <div className="card in2 role-opp-route">
          <b>Approval route</b>
          <p className="mut">{esc(route.snap || route.pol || 'Governance route')}</p>
          <WorkflowStatusTracker
            steps={route.steps.map((s, i) => ({
              key: `${s.role}-${i}`,
              label: `${vaRoleLabel(s.role)} · ${esc(s.who)}${s.dec ? ` · ${s.dec.d}` : ''}`,
              done: Boolean(s.dec),
              current: !s.dec && route.steps.slice(0, i).every((x) => x.dec),
            }))}
          />
        </div>
      ) : null}

      {!canAct ? (
        <p className="note i role-opp-readonly-banner">No active approval action is assigned to you for this opportunity.</p>
      ) : null}

      {renewal ? (
        <>
          <CollapsibleSection title="Regional COLA" id="sec-cola">
            <RenewalWorkspace
              c={c}
              v={reviewV}
              user={user}
              db={db}
              work={work}
              editable={false}
              uiUid={user.id}
              persist={() => undefined}
              onColaNote={() => undefined}
              onToast={() => undefined}
              showColaSection
              showUtilizationSection={false}
            />
          </CollapsibleSection>
          <CollapsibleSection title="Utilized vs Prior SOW" id="sec-util">
            <RenewalWorkspace
              c={c}
              v={reviewV}
              user={user}
              db={db}
              work={work}
              editable={false}
              uiUid={user.id}
              persist={() => undefined}
              onColaNote={() => undefined}
              onToast={() => undefined}
              showColaSection={false}
              showUtilizationSection
            />
          </CollapsibleSection>
        </>
      ) : null}

      <CollapsibleSection title="Financial Snapshot" id="sec-fin">
        <FinancialSummary
          c={c}
          v={reviewV}
          work={work}
          user={user}
          db={db}
          mode={mode}
          apiFinancial={fin}
          savedFinancial={liveCaseBundle?.savedFinancial ?? null}
          draftSavedAt={liveCaseBundle?.draftSavedAt ?? null}
          editable={false}
          onBench={() => undefined}
          onOpenSimulation={() => undefined}
          approvedQuote={undefined}
        />
      </CollapsibleSection>

      <CollapsibleSection title="Resource Estimation" id="sec-eff">
        <ResourceReadOnly work={work} region={c.region ?? undefined} />
      </CollapsibleSection>

      <CollapsibleSection title="Additional Costs" id="sec-odc">
        <AdditionalCostsReadOnly work={work} />
      </CollapsibleSection>

      <CollapsibleSection title="Pricing Deviations" id="sec-dev">
        <p className="mut">
          {c.ev?.length
            ? c.ev.slice(-5).map((e) => `${fT(e.ts)} · ${esc(e.type)}: ${esc(e.txt)}`).join('\n')
            : 'No recorded deviations for this version.'}
        </p>
      </CollapsibleSection>

      <CollapsibleSection title="Previous Versions" defaultOpen={false} id="sec-rev">
        <ul className="role-opp-version-list">
          {c.vs.map((row) => (
            <li key={row.n}>
              V{row.n} · {row.state} · {row.by ? esc(row.by) : '—'}
            </li>
          ))}
        </ul>
      </CollapsibleSection>

      <div className="role-opp-actions card in2">
        <label className="role-opp-comments">
          Reviewer comments
          <textarea
            className="in2"
            rows={3}
            value={comments}
            disabled={!canAct}
            onChange={(e) => setComments(e.target.value)}
            placeholder={canAct ? 'Comments required when returning for rework' : 'Read-only'}
          />
        </label>
        <div className="role-opp-action-row">
          <button type="button" className="btn er" disabled={!canAct} onClick={() => onDecide('Rejected', comments)}>
            Reject
          </button>
          <button
            type="button"
            className="btn wa"
            disabled={!canAct}
            onClick={() => onDecide('Returned', comments)}
          >
            Return for rework
          </button>
          <button type="button" className="btn p" disabled={!canAct} onClick={() => onDecide('Approved', comments)}>
            Approve
          </button>
        </div>
      </div>
    </OpportunityDetailShell>
  );
}

function MetaField({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <span className="mut">{label}</span>
      <div>
        <b>{esc(value)}</b>
      </div>
    </div>
  );
}

function SummaryCard({ title, value }: { title: string; value: string }) {
  return (
    <div className="role-opp-summary-card">
      <span className="mut">{title}</span>
      <b>{value}</b>
    </div>
  );
}

function ResourceReadOnly({ work, region }: { work: WorkCopy; region?: string }) {
  const rows = [
    ...work.on.map((r) => ({ side: 'Onshore', r })),
    ...work.off.map((r) => ({ side: 'Offshore', r })),
  ];
  if (!rows.length) return <p className="mut">No resource rows captured.</p>;
  return (
    <table className="tw">
      <thead>
        <tr>
          <th>Side</th>
          <th>Role</th>
          <th>Experience</th>
          <th>Location</th>
          <th>People</th>
          <th>Months</th>
        </tr>
      </thead>
      <tbody>
        {rows.map(({ side, r }, i) => (
          <tr key={r.id + i}>
            <td>{side}</td>
            <td>{esc(r.roleLabel || r.role)}</td>
            <td>{esc(r.exp)}</td>
            <td>{esc(r.location || region || '')}</td>
            <td>{r.ppl}</td>
            <td>{r.mo}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function AdditionalCostsReadOnly({ work }: { work: WorkCopy }) {
  const rows = work.odc ?? [];
  if (!rows.length) return <p className="mut">No additional costs.</p>;
  return (
    <table className="tw">
      <thead>
        <tr>
          <th>Description</th>
          <th>Amount</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={`${r.item}-${i}`}>
            <td>{esc(r.item)}</td>
            <td>{money(Number(r.quantity) * Number(r.unitCost) * Number(r.months || 1))}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
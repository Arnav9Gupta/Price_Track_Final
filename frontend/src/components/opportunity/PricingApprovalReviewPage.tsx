import { useMemo, useState } from 'react';
import { money, esc } from '../../domain/format';
import { displayGmRatio, displayMoney, displayPcFraction } from '../../live/liveDisplay';
import { isRenewal } from '../../domain/deckHelpers';
import { latest } from '../../domain/permissions';
import type { AppDatabase, DemoUser, PricingCase, Version, WorkCopy } from '../../domain/types';
import type { AppDataMode, LiveCaseBundle } from '../../context/AppDataContext';
import type { VersionApprovalDetail } from '../../live/liveApprovalByVersion';
import { routeForVersionDetail } from '../../live/liveApprovalByVersion';
import { liveMyApprovalStep, pendingRequestId } from '../../live/liveApprovalRoute';
import { caseUserLabel } from '../../domain/caseDisplay';
import { FinancialSummary } from '../case/FinancialSummary';
import { RenewalWorkspace } from '../case/RenewalWorkspace';
import { CollapsibleSection } from './CollapsibleSection';
import { OpportunityDetailShell, RoleKpiMetric } from './OpportunityDetailShell';
import { WorkflowStatusTracker } from './WorkflowStatusTracker';
import { RoleCaseSummary } from './RoleCaseSummary';
import { approvalWorkflowStages, formatDeviationLine, pricingDeviationRows } from './roleWorkspaceHelpers';
import { usesReviewerWorkspaceChrome } from './roleWorkspaceUi';
import { displayCatalogItemName } from '../../domain/displayText';
import { SOURCE_BADGE_ASSIGNMENT } from './caseSummaryBadges';

function pickReviewVersion(
  c: PricingCase,
  detailsByVersion: Record<number, VersionApprovalDetail | null> | null | undefined,
): Version {
  const ordered = [...c.vs].sort((a, b) => b.n - a.n);
  for (const ver of ordered) {
    const d = detailsByVersion?.[ver.n];
    if (d?.request && ['Pending', 'Approved', 'ChangesRequested'].includes(String(d.request.status ?? ''))) {
      return ver;
    }
    if (ver.state === 'Submitted' || ver.state === 'Approved' || ver.state === 'Returned') return ver;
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
  onClose,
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
  onClose: () => void;
  onDecide: (d: 'Approved' | 'Returned' | 'Rejected', reason: string) => void;
}) {
  const detailsByVersion =
    (liveCaseBundle?.approvalDetailsByVersion as Record<number, VersionApprovalDetail | null> | null) ?? null;
  const reviewV = useMemo(() => pickReviewVersion(c, detailsByVersion), [c, detailsByVersion]);
  const detail = detailsByVersion?.[reviewV.n] ?? null;
  const route = routeForVersionDetail(detail, reviewV.n) ?? reviewV.approvalSnapshot ?? c.route;
  const approvalDetail = detail as Parameters<typeof liveMyApprovalStep>[0];
  const myStep = mode === 'live' ? liveMyApprovalStep(approvalDetail, sessionUserId) : null;
  const canAct = mode === 'live' ? Boolean(myStep && pendingRequestId(approvalDetail)) : false;
  const [comments, setComments] = useState('');
  const renewal = isRenewal(c);

  const versionFin = detail?.version_financial ?? null;
  const fin = (versionFin ?? liveCaseBundle?.financial ?? null) as Record<string, unknown> | null;
  const revenue =
    fin?.total_revenue != null
      ? Number(fin.total_revenue)
      : c.quote != null
        ? Number(c.quote)
        : null;
  const cost = fin?.total_cost != null ? Number(fin.total_cost) : null;
  const cm =
    fin?.cm_pct != null
      ? Number(fin.cm_pct)
      : fin?.contribution_margin_pct != null
        ? Number(fin.contribution_margin_pct)
        : null;
  const actualOverallGm =
    fin?.actual_overall_gm_pct != null
      ? Number(fin.actual_overall_gm_pct)
      : fin?.total_projected_gm_pct != null
        ? Number(fin.total_projected_gm_pct)
        : route?.gm != null
          ? Number(route.gm)
          : null;
  const submittedByLabel =
    detail?.submitted_by?.display_name?.trim() ||
    (detail?.submitted_by?.email?.trim() ?? '') ||
    (reviewV.by?.trim() ?? '');

  const reviewSubmitted =
    reviewV.state !== 'Draft' || Boolean(detail?.request?.status && detail.request.status !== 'Draft');
  const activeRouteStep = route?.steps?.find((s) => !s.dec);
  const assignedReviewer =
    activeRouteStep?.who && String(activeRouteStep.who).trim() && activeRouteStep.who !== 'Assigned reviewer'
      ? String(activeRouteStep.who)
      : null;

  const deviations = pricingDeviationRows(c, reviewV.n);
  const workflowSteps = approvalWorkflowStages(c, route, reviewSubmitted, assignedReviewer);

  const reviewerChrome = usesReviewerWorkspaceChrome(user);

  const summaryExtra = [
    ...(reviewSubmitted && submittedByLabel
      ? [{ label: 'Submitted by', value: esc(submittedByLabel) }]
      : []),
    ...(assignedReviewer
      ? [{ label: 'Assigned reviewer', value: esc(assignedReviewer), tag: SOURCE_BADGE_ASSIGNMENT }]
      : []),
  ];

  const readOnlyBanner = !canAct
    ? 'No active approval action is assigned to you for this opportunity.'
    : null;

  return (
    <OpportunityDetailShell
      reviewerChrome={reviewerChrome}
      pageTitle="Pricing Approval Review"
      c={c}
      v={v}
      displayVersion={reviewV}
      headerMode="approval"
      ariaLabel="Pricing approval review"
      onBack={onBack}
      onClose={onClose}
      onHistory={() => document.getElementById('sec-rev')?.scrollIntoView({ block: 'start' })}
      kpiStrip={
        <>
          <RoleKpiMetric label="Case reference" value={caseUserLabel(c, mode)} />
          <RoleKpiMetric
            label="Revenue"
            value={revenue != null && Number.isFinite(revenue) ? displayMoney(revenue, mode) : '—'}
          />
          <RoleKpiMetric
            label="Cost"
            value={cost != null && Number.isFinite(cost) ? displayMoney(cost, mode) : '—'}
          />
          <RoleKpiMetric
            label="CM %"
            value={cm != null && Number.isFinite(cm) ? displayPcFraction(cm, mode) : '—'}
          />
          <RoleKpiMetric
            label="Actual Overall GM"
            value={
              actualOverallGm != null && Number.isFinite(actualOverallGm)
                ? displayGmRatio(actualOverallGm, mode)
                : '—'
            }
          />
          <span className="sp" />
        </>
      }
      readOnlyBanner={readOnlyBanner}
      footerStatus={
        canAct
          ? 'You are the assigned reviewer for the current approval stage.'
          : 'Read-only — no approval action assigned to you.'
      }
      footerActions={
        <>
          <button type="button" className="btn er" disabled={!canAct} onClick={() => onDecide('Rejected', comments)}>
            Reject
          </button>
          <button type="button" className="btn wa" disabled={!canAct} onClick={() => onDecide('Returned', comments)}>
            Return for rework
          </button>
          <button type="button" className="btn p" disabled={!canAct} onClick={() => onDecide('Approved', comments)}>
            Approve
          </button>
        </>
      }
    >
      <RoleCaseSummary c={c} v={reviewV} user={user} mode={mode} variant="approval" extra={summaryExtra} />

      {route ? (
        <div className="path-panel role-opp-route-panel">
          <b>Approval route</b>
          <p className="mut">{esc(route.snap || route.pol || 'Governance-driven route')}</p>
          <WorkflowStatusTracker steps={workflowSteps} />
        </div>
      ) : (
        <WorkflowStatusTracker steps={workflowSteps} />
      )}

      {renewal ? (
        <>
          <CollapsibleSection title="Regional COLA" id="sec-cola" iconKey="cola" hideLeadingIcon={reviewerChrome} defaultOpen={false}>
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
              mode={mode === 'live' ? 'live' : 'preview'}
            />
          </CollapsibleSection>
          <CollapsibleSection title="Utilized vs Prior SOW" id="sec-util" iconKey="util" hideLeadingIcon={reviewerChrome} defaultOpen={false}>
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
              mode={mode === 'live' ? 'live' : 'preview'}
            />
          </CollapsibleSection>
        </>
      ) : null}

      <CollapsibleSection title="Financial Snapshot" id="sec-fin" iconKey="fin" hideLeadingIcon={reviewerChrome} defaultOpen={false}>
        <FinancialSummary
          c={c}
          v={reviewV}
          work={work}
          user={user}
          db={db}
          mode={mode}
          apiFinancial={versionFin ? (versionFin as Record<string, unknown>) : fin}
          savedFinancial={liveCaseBundle?.savedFinancial ?? null}
          draftSavedAt={liveCaseBundle?.draftSavedAt ?? null}
          editable={false}
          onBench={() => undefined}
          onOpenSimulation={() => undefined}
          approvedQuote={undefined}
        />
      </CollapsibleSection>

      <CollapsibleSection title="Resource Estimation" id="sec-eff" iconKey="eff" hideLeadingIcon={reviewerChrome} defaultOpen={false}>
        <ResourceReadOnly work={work} region={c.region ?? undefined} reviewerChrome={reviewerChrome} />
      </CollapsibleSection>

      <CollapsibleSection title="Additional Costs" id="sec-odc" iconKey="odc" hideLeadingIcon={reviewerChrome} defaultOpen={false}>
        <AdditionalCostsReadOnly work={work} compactTable={reviewerChrome} />
      </CollapsibleSection>

      <CollapsibleSection title="Pricing Deviations" id="sec-dev" iconKey="dev" hideLeadingIcon={reviewerChrome} defaultOpen={false}>
        {deviations.length ? (
          <ul className="role-opp-deviation-list">
            {deviations.map((e, i) => (
              <li key={i}>{formatDeviationLine(e)}</li>
            ))}
          </ul>
        ) : (
          <p className="mut">No pricing deviations recorded for this version.</p>
        )}
      </CollapsibleSection>

      <CollapsibleSection title="Previous Versions" id="sec-rev" iconKey="rev" hideLeadingIcon={reviewerChrome} defaultOpen={false}>
        <ul className="role-opp-version-list">
          {c.vs.map((row) => (
            <li key={row.n}>
              V{row.n} · {row.state} · {row.by ? esc(row.by) : '—'}
            </li>
          ))}
        </ul>
      </CollapsibleSection>

      <section className="sec role-opp-comments-sec">
        <div className="cardh">
          <b>Reviewer comments</b>
        </div>
        <div className="in2">
          <textarea
            className="in2 role-opp-comments-input"
            rows={3}
            value={comments}
            disabled={!canAct}
            onChange={(e) => setComments(e.target.value)}
            placeholder={canAct ? 'Comments required when returning for rework' : 'Read-only'}
          />
        </div>
      </section>
    </OpportunityDetailShell>
  );
}

function ResourceReadOnly({
  work,
  region,
  reviewerChrome,
}: {
  work: WorkCopy;
  region?: string;
  reviewerChrome: boolean;
}) {
  const rows = [
    ...work.on.map((r) => ({ side: 'Onshore', r })),
    ...work.off.map((r) => ({ side: 'Offshore', r })),
  ];
  if (!rows.length) return <p className="mut">No resource rows captured.</p>;
  return (
    <table className={`tw${reviewerChrome ? ' role-opp-resource-table' : ''}`}>
      <thead>
        <tr>
          <th className="col-side">Side</th>
          <th className="col-role">Role</th>
          <th>Experience</th>
          <th className="col-location">Location</th>
          <th>People</th>
          <th>Months</th>
        </tr>
      </thead>
      <tbody>
        {rows.map(({ side, r }, i) => (
          <tr key={r.id + i}>
            <td className="col-side">{side}</td>
            <td className="col-role">{esc(r.roleLabel || r.role)}</td>
            <td>{esc(r.exp)}</td>
            <td className="col-location">{esc(r.location || region || '')}</td>
            <td className="r">{r.ppl}</td>
            <td className="r">{r.mo}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function AdditionalCostsReadOnly({
  work,
  compactTable,
}: {
  work: WorkCopy;
  compactTable: boolean;
}) {
  const rows = work.odc ?? [];
  if (!rows.length) return <p className="mut">No additional costs.</p>;
  return (
    <div className={compactTable ? 'role-opp-additional-costs-wrap' : undefined}>
      <table className={compactTable ? 'role-opp-additional-costs-table' : 'tw'}>
      <colgroup>
        <col className="col-description" />
        <col className="col-amount" />
      </colgroup>
      <thead>
        <tr>
          <th className="col-description">Description</th>
          <th className="col-amount">Amount</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={`${r.item}-${i}`}>
            <td className="col-description">{displayCatalogItemName(r.item)}</td>
            <td className="r col-amount">{money(Number(r.quantity) * Number(r.unitCost) * Number(r.months || 1))}</td>
          </tr>
        ))}
      </tbody>
    </table>
    </div>
  );
}
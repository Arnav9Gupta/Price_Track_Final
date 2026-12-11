import type { ReactNode } from 'react';
import { VALUE_POLICY } from '../../domain/constants';
import { totals, versionSig } from '../../domain/calc';
import { isRenewal } from '../../domain/deckHelpers';
import { totalsWithRenewalCola } from '../../domain/renewalCola';
import { fT, money, pc } from '../../domain/format';
import { displayMoney } from '../../live/liveDisplay';
import { costOk, revOk } from '../../domain/permissions';
import { workSig } from '../../domain/scenario';
import type { AppDataMode } from '../../context/AppDataContext';
import { formatLiveCm, formatLiveMoney, parseLiveFinancial } from '../../live/liveFinancial';
import { formatLiveSavedCalculation } from '../../live/liveSavedCalculation';
import { financialSummaryLiveCmState } from '../../live/liveFinancialSummaryCmDisplay';
import {
  LOW_OVERALL_CM_WARNING,
  resolveLiveOverallCmForWarning,
} from '../../live/liveLowContributionMargin';
import type { AppDatabase, DemoUser, PricingCase, Version, WorkCopy } from '../../domain/types';

const CM_WARN_ICON = (
  <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
    <path d="M12 8v5m0 3h.01" strokeLinecap="round" />
    <path d="M10.3 4.3 2.4 18.1A2 2 0 0 0 4.1 21h15.8a2 2 0 0 0 1.7-2.9L13.7 4.3a2 2 0 0 0-3.4 0z" />
  </svg>
);

const SIMULATION_ICON = (
  <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="3" y="4" width="7" height="7" rx="1.5" />
    <rect x="14" y="4" width="7" height="7" rx="1.5" />
    <path d="M5 17h14m-4-3 4 3-4 3" />
  </svg>
);

function unavail(why: string) {
  return (
    <span className="miss" title={why}>
      Unavailable
    </span>
  );
}

function FinMetricCell({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="fin-metric-cell">
      <span className="fin-metric-label">{label}</span>
      <span className="fin-metric-value">{value}</span>
    </div>
  );
}

export function FinancialSummary({
  c,
  v,
  work,
  user,
  db,
  editable,
  mode = 'preview',
  apiFinancial,
  savedFinancial,
  draftSavedAt,
  onBench,
  onOpenSimulation,
  approvedQuote,
}: {
  c: PricingCase;
  v: Version;
  work: WorkCopy;
  user: DemoUser;
  db: AppDatabase;
  editable: boolean;
  mode?: AppDataMode;
  apiFinancial?: Record<string, unknown> | null;
  savedFinancial?: Record<string, unknown> | null;
  draftSavedAt?: string | null;
  onBench: (v: string) => void;
  onOpenSimulation: () => void;
  /** Captured approved version total_revenue (not working-draft preview). */
  approvedQuote?: number | null;
}) {
  const liveFin = mode === 'live' ? parseLiveFinancial(apiFinancial ?? null) : null;
  const permissionBlockers =
    liveFin?.blockers.filter((b) => /financial permission/i.test(b)) ?? [];
  const t = isRenewal(c)
    ? totalsWithRenewalCola(c, v, work, db)
    : totals(work.on, work.off, work.bench, work.odc, work.legacyODC, work.legacyAdditionalCost, db);
  const cost = costOk(user, db, mode);
  const revenueVisible = revOk(user, db, mode);
  const why = t.rows ? 'Complete all rows and resolve missing rates' : 'Add resource rows';
  const stale = v.savedSig != null && workSig(work) !== versionSig({ on: work.on, off: work.off, bench: work.bench, odc: work.odc });
  const restricted = <span className="rs">Restricted</span>;
  const projectedOn = `${Math.round(VALUE_POLICY.onshoreExpectedGM * 100)}%`;
  const projectedOff = `${Math.round(VALUE_POLICY.offshoreExpectedGM * 100)}%`;
  const coveragePending = [...work.on, ...work.off].some(
    (r) => r.bill !== '' && r.bill != null && Number(r.bill) < 100 && !['Yes', 'No'].includes(r.covered || ''),
  );
  const savedText =
    mode === 'live'
      ? formatLiveSavedCalculation(savedFinancial, draftSavedAt)
      : v.savedRes
        ? v.savedRes.rev == null
          ? 'Saved with incomplete inputs (unavailable)'
          : `Revenue ${money(v.savedRes.rev)}${cost && v.savedRes.cm != null ? ` · CM ${pc(v.savedRes.cm)}` : ''} · saved ${fT(v.savedRes.ts)}`
        : 'Not saved yet';
  const useClientTotals = mode === 'live' && cost;
  const finMoney = (n: number | null | undefined) =>
    n == null || !Number.isFinite(n) ? null : displayMoney(n, mode);
  const heroRevenue = useClientTotals
    ? t.rev == null
      ? 'Not calculated'
      : finMoney(t.rev)!
    : t.rev == null
      ? 'Not calculated'
      : finMoney(t.rev)!;
  const heroCost = useClientTotals
    ? t.cost == null
      ? 'Not calculated'
      : finMoney(t.cost)!
    : cost
      ? t.cost == null
        ? 'Not calculated'
        : finMoney(t.cost)!
      : 'Restricted';
  const overallCmForWarning =
    mode === 'live'
      ? resolveLiveOverallCmForWarning(c, v, work, db, apiFinancial)
      : t.cm != null && Number.isFinite(t.cm)
        ? t.cm
        : null;
  const { lowCmWarning, showBanner } = financialSummaryLiveCmState(mode, overallCmForWarning);
  const heroCmFraction =
    mode === 'live'
      ? overallCmForWarning
      : t.cm != null && Number.isFinite(t.cm)
        ? t.cm
        : null;
  const heroCm =
    useClientTotals
      ? formatLiveCm(heroCmFraction)
      : cost
        ? mode === 'live'
          ? formatLiveCm(heroCmFraction)
          : pc(t.cm)
        : 'Restricted';
  const heroCmNode = lowCmWarning ? (
    <span className="low-cm-warn" style={{ color: '#9b2323', display: 'inline-flex', alignItems: 'center', gap: 6 }}>
      {CM_WARN_ICON}
      <b>{heroCm}</b>
    </span>
  ) : (
    <b>{heroCm}</b>
  );

  const liveOnCost = useClientTotals
    ? t.on.cost == null
      ? null
      : finMoney(t.on.cost)
    : liveFin?.onshoreResourceCost != null
      ? formatLiveMoney(liveFin.onshoreResourceCost)
      : null;
  const liveOffCost = useClientTotals
    ? t.off.cost == null
      ? null
      : finMoney(t.off.cost)
    : liveFin?.offshoreResourceCost != null
      ? formatLiveMoney(liveFin.offshoreResourceCost)
      : null;
  const benchBaseAmount = useClientTotals
    ? t.benchBase
    : liveFin?.benchBaseCost ?? null;
  const chargeableUnusedAmount = useClientTotals
    ? t.chargeableUnused
    : liveFin?.chargeableUnusedCost ?? null;
  const benchTotalAmount = useClientTotals ? t.bench : liveFin?.benchCost ?? null;
  const liveTotalCost = useClientTotals
    ? t.cost == null
      ? null
      : finMoney(t.cost)
    : liveFin?.provisionalCost != null
      ? formatLiveMoney(liveFin.provisionalCost)
      : null;
  const liveTotalRev = useClientTotals
    ? t.rev == null
      ? null
      : finMoney(t.rev)
    : liveFin?.provisionalRevenue != null
      ? formatLiveMoney(liveFin.provisionalRevenue)
      : null;
  const benchBreakdown = (base: number | null | undefined, chargeable: number | null | undefined, total: number | null | undefined) => {
    const fmt = (v: number | null | undefined) =>
      v == null || !Number.isFinite(v) ? unavail(why) : finMoney(v)!;
    return (
      <div className="bench-breakdown">
        <div>
          <span className="mut">Base</span> {fmt(base)}
        </div>
        <div>
          <span className="mut">Chargeable unused</span> {fmt(chargeable)}
        </div>
        <div>
          <b>Total bench</b> {fmt(total)}
        </div>
      </div>
    );
  };
  const tableCmFraction =
    mode === 'live' ? heroCmFraction : t.cm != null && Number.isFinite(t.cm) ? t.cm : null;
  const liveTableCm = useClientTotals
    ? tableCmFraction == null
      ? unavail(why)
      : lowCmWarning
        ? (
            <span style={{ color: '#9b2323', display: 'inline-flex', alignItems: 'center', gap: 4 }}>
              {CM_WARN_ICON}
              {formatLiveCm(tableCmFraction)}
            </span>
          )
        : formatLiveCm(tableCmFraction)
    : cost
      ? tableCmFraction == null
        ? unavail(why)
        : mode === 'live'
          ? lowCmWarning
            ? (
                <span style={{ color: '#9b2323', display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                  {CM_WARN_ICON}
                  {formatLiveCm(tableCmFraction)}
                </span>
              )
            : formatLiveCm(tableCmFraction)
          : pc(t.cm)
      : 'Restricted';
  const benchField = editable ? (
    <>
      <input
        className="in"
        style={{ width: 60, textAlign: 'right' }}
        type="number"
        value={work.bench}
        aria-label="Bench loading %"
        onChange={(e) => onBench(e.target.value)}
      />{' '}
      %
    </>
  ) : (
    `${work.bench}%`
  );

  return (
    <>
      {mode === 'live' && permissionBlockers.length ? (
        <div className="note e" role="status" style={{ marginBottom: 6 }}>
          Cost visibility: {permissionBlockers.join(' · ')} — run financial_view grant or sign in with financial permission.
        </div>
      ) : null}
      {mode === 'live' && showBanner ? (
        <div className="note e" role="status" style={{ marginBottom: 6 }}>
          {CM_WARN_ICON} {LOW_OVERALL_CM_WARNING}
        </div>
      ) : null}
      {coveragePending && (
        <div className="note i unused-pending" role="status">
          Resource cost is provisional until Unused Capacity Covered in the Project is selected for every applicable row.{' '}
          {editable ? 'Approval is blocked.' : 'Historical saved figures are preserved.'}
        </div>
      )}
      {stale && (
        <div className="note" style={{ marginBottom: 6 }}>
          Saved calculation is <b>stale</b> — inputs changed since the last save. Values below recalculate live; save the draft to refresh the saved result.
        </div>
      )}
      {t.rows === 0 && (
        <div className="note" style={{ marginBottom: 6 }}>
          No resource rows yet — nothing to calculate. Missing values are never treated as zero.
        </div>
      )}
      <div className="finhero fin-hero-grid">
        <div className="fin-hero-card">
          <small>TOTAL REVENUE · {mode === 'live' ? 'FASTAPI PROVISIONAL' : 'ESTIMATE'}</small>
          <b>{heroRevenue}</b>
          <small>{mode === 'live' ? 'Current workspace inputs (Additional Costs use last saved commit)' : 'Based on resource requirements'}</small>
        </div>
        <div className="fin-hero-card">
          <small>TOTAL COST · INCLUDING BENCH</small>
          <b>{heroCost}</b>
          <small>Onshore and offshore combined</small>
        </div>
        <div className="fin-hero-card">
          <small>CONTRIBUTION MARGIN</small>
          {heroCmNode}
          <small>{mode === 'live' ? 'Backend provisional CM' : t.cm == null ? 'Complete resource inputs' : 'Approval policy pending confirmation'}</small>
        </div>
      </div>
      <div className="fin-details-grid" role="table" aria-label="Financial details">
        <FinMetricCell
          label="Onshore cost"
          value={
            cost
              ? liveOnCost ?? (t.on.cost == null ? unavail(why) : mode === 'live' ? finMoney(t.on.cost)! : money(t.on.cost))
              : restricted
          }
        />
        <FinMetricCell
          label="Offshore cost"
          value={
            cost
              ? liveOffCost ?? (t.off.cost == null ? unavail(why) : mode === 'live' ? finMoney(t.off.cost)! : money(t.off.cost))
              : restricted
          }
        />
        <FinMetricCell label="Bench loading %" value={benchField} />
        <FinMetricCell
          label={mode === 'live' ? 'Bench loading cost' : 'Calculated bench amount'}
          value={
            cost
              ? mode === 'live'
                ? benchBreakdown(benchBaseAmount, chargeableUnusedAmount, benchTotalAmount)
                : benchTotalAmount == null
                  ? unavail(why)
                  : money(benchTotalAmount)
              : restricted
          }
        />
        <FinMetricCell
          label="Combined total cost"
          value={
            cost
              ? liveTotalCost ??
                (t.cost == null ? unavail(why) : mode === 'live' ? finMoney(t.cost)! : money(t.cost))
              : restricted
          }
        />
        <FinMetricCell
          label="Total revenue (calculated)"
          value={liveTotalRev ?? (t.rev == null ? unavail(why) : mode === 'live' ? finMoney(t.rev)! : money(t.rev))}
        />
        <FinMetricCell label="Contribution margin %" value={liveTableCm} />
        <FinMetricCell
          label="Projected Onshore GM"
          value={
            mode === 'live' && liveFin?.projectedOnshoreGm != null
              ? `${Math.round(liveFin.projectedOnshoreGm * 100)}%`
              : projectedOn
          }
        />
        <FinMetricCell
          label="Projected Offshore GM"
          value={
            mode === 'live' && liveFin?.projectedOffshoreGm != null
              ? `${Math.round(liveFin.projectedOffshoreGm * 100)}%`
              : projectedOff
          }
        />
        <FinMetricCell
          label="Additional Costs"
          value={
            cost
              ? t.odc?.cost == null
                ? unavail('Complete the entered Additional Costs')
                : mode === 'live'
                  ? finMoney(t.odc.cost)!
                  : money(t.odc.cost)
              : restricted
          }
        />
        <FinMetricCell
          label="Total project cost · including Additional Costs"
          value={
            cost
              ? t.cost == null
                ? unavail('Incomplete')
                : mode === 'live'
                  ? finMoney(t.cost)!
                  : money(t.cost)
              : restricted
          }
        />
        <FinMetricCell label="Cost treatment" value="Additional Costs exclude bench loading" />
      </div>
      <div className="fin-details-span">
        <FinMetricCell
          label="Approved quote"
          value={
            approvedQuote != null && Number.isFinite(approvedQuote) ? (
              money(approvedQuote)
            ) : typeof c.quote === 'number' ? (
              money(c.quote)
            ) : (
              <span className="mut">Not set — recorded at approval from captured version financials</span>
            )
          }
        />
        <FinMetricCell label="Opportunity amount" value={revOk(user, db, mode) ? money(c.src) : 'Restricted'} />
      </div>
      <div className="fin-details-full saved-compact">
        <span className="fin-metric-label">Saved Calculation</span>
        <span className="saved-value">{savedText}</span>
        <button
          type="button"
          className="btn sm simulation-launch"
          id="scenario-launch"
          title="Open Simulation"
          aria-label="Open Simulation"
          onClick={onOpenSimulation}
        >
          {SIMULATION_ICON}
        </button>
      </div>
    </>
  );
}
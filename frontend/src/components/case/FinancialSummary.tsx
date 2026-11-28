import type { ReactNode } from 'react';
import { VALUE_POLICY } from '../../domain/constants';
import { totals, versionSig } from '../../domain/calc';
import { isRenewal } from '../../domain/deckHelpers';
import { totalsWithRenewalCola } from '../../domain/renewalCola';
import { fT, money, pc } from '../../domain/format';
import { costOk, revOk } from '../../domain/permissions';
import { workSig } from '../../domain/scenario';
import type { AppDatabase, DemoUser, PricingCase, Version, WorkCopy } from '../../domain/types';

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

export function FinancialSummary({
  c,
  v,
  work,
  user,
  db,
  editable,
  onBench,
  onOpenSimulation,
}: {
  c: PricingCase;
  v: Version;
  work: WorkCopy;
  user: DemoUser;
  db: AppDatabase;
  editable: boolean;
  onBench: (v: string) => void;
  onOpenSimulation: () => void;
}) {
  const t = isRenewal(c)
    ? totalsWithRenewalCola(c, v, work, db)
    : totals(work.on, work.off, work.bench, work.odc, work.legacyODC, work.legacyAdditionalCost, db);
  const cost = costOk(user, db);
  const why = t.rows ? 'Complete all rows and resolve missing rates' : 'Add resource rows';
  const stale = v.savedSig != null && workSig(work) !== versionSig({ on: work.on, off: work.off, bench: work.bench, odc: work.odc });
  const restricted = <span className="rs">Restricted</span>;
  const projectedOn = `${Math.round(VALUE_POLICY.onshoreExpectedGM * 100)}%`;
  const projectedOff = `${Math.round(VALUE_POLICY.offshoreExpectedGM * 100)}%`;
  const coveragePending = [...work.on, ...work.off].some(
    (r) => r.bill !== '' && r.bill != null && Number(r.bill) < 100 && !['Yes', 'No'].includes(r.covered || ''),
  );
  const savedText = v.savedRes
    ? v.savedRes.rev == null
      ? 'Saved with incomplete inputs (unavailable)'
      : `Revenue ${money(v.savedRes.rev)}${cost && v.savedRes.cm != null ? ` · CM ${pc(v.savedRes.cm)}` : ''} · saved ${fT(v.savedRes.ts)}`
    : 'Not saved yet';

  const row = (a: [string, ReactNode], b: [string, ReactNode], c2: [string, ReactNode]) => (
    <tr key={a[0] + b[0] + c2[0]}>
      <td className="mut">{a[0]}</td>
      <td className="r">{a[1]}</td>
      <td className="mut">{b[0]}</td>
      <td className="r">{b[1]}</td>
      <td className="mut">{c2[0]}</td>
      <td className="r">{c2[1]}</td>
    </tr>
  );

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
      <div className="finhero">
        <div>
          <small>TOTAL REVENUE · ESTIMATE</small>
          <b>{t.rev == null ? 'Not calculated' : money(t.rev)}</b>
          <small>Based on resource requirements</small>
        </div>
        <div>
          <small>TOTAL COST · INCLUDING BENCH</small>
          <b>{cost ? (t.cost == null ? 'Not calculated' : money(t.cost)) : 'Restricted'}</b>
          <small>Onshore and offshore combined</small>
        </div>
        <div>
          <small>CONTRIBUTION MARGIN</small>
          <b>{cost ? pc(t.cm) : 'Restricted'}</b>
          <small>{t.cm == null ? 'Complete resource inputs' : 'Approval policy pending confirmation'}</small>
        </div>
      </div>
      <table className="fin">
        <tbody>
          {row(
            ['Onshore cost', cost ? (t.on.cost == null ? unavail(why) : money(t.on.cost)) : restricted],
            ['Offshore cost', cost ? (t.off.cost == null ? unavail(why) : money(t.off.cost)) : restricted],
            ['Bench loading %', benchField],
          )}
          {row(
            ['Calculated bench amount', cost ? (t.bench == null ? unavail(why) : money(t.bench)) : restricted],
            ['Combined total cost', cost ? (t.cost == null ? unavail(why) : money(t.cost)) : restricted],
            ['Total revenue (calculated)', t.rev == null ? unavail(why) : money(t.rev)],
          )}
          {row(
            ['Contribution margin %', cost ? (t.cm == null ? unavail(why) : pc(t.cm)) : restricted],
            ['Projected Onshore GM', <b key="on-gm">{projectedOn}</b>],
            ['Projected Offshore GM', <b key="off-gm">{projectedOff}</b>],
          )}
          <tr>
            <td className="mut">Additional Costs</td>
            <td className="r">
              {cost
                ? t.odc?.cost == null
                  ? unavail('Complete the entered Additional Costs')
                  : money(t.odc.cost)
                : restricted}
            </td>
            <td className="mut">Total project cost · including Additional Costs</td>
            <td className="r">
              {cost ? (t.cost == null ? unavail('Incomplete') : money(t.cost)) : restricted}
            </td>
            <td className="mut">Cost treatment</td>
            <td>Additional Costs exclude bench loading</td>
          </tr>
          <tr className="simulation-row">
            <td className="mut">Approved quote</td>
            <td className="r" colSpan={2}>
              {typeof c.quote === 'number' ? money(c.quote) : <span className="mut">Not set — recorded at approval (demo)</span>}
            </td>
            <td className="mut">Opportunity amount</td>
            <td className="r" colSpan={2}>
              {revOk(user) ? money(c.src) : 'Restricted'}
            </td>
          </tr>
          <tr>
            <td colSpan={6}>
              <div className="saved-compact">
                <span className="mut">Saved Calculation</span>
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
            </td>
          </tr>
        </tbody>
      </table>
    </>
  );
}
import { useCallback, useState } from 'react';
import { TBC, TYPES } from '../../domain/constants';
import { esc } from '../../domain/format';
import { displayMoney, displayPcFraction } from '../../live/liveDisplay';
import { isRenewal } from '../../domain/deckHelpers';
import { adminAreas, latest } from '../../domain/permissions';
import { resolveColaMaster, totalsWithRenewalCola, validRegionalPct } from '../../domain/renewalCola';
import { computeUtilization } from '../../domain/renewalUtilization';
import type { AppDatabase, DemoUser, PricingCase, Version, WorkCopy } from '../../domain/types';
import { markRenewalColaReviewed, persistRegionalCola } from '../../preview/previewActions';
import {
  colaCalculationLabel,
  numOrNull,
  resolveMasterColaPct,
  resolveVersionColaPct,
  type RenewalReviewApi,
} from '../../live/liveRenewalReviewState';
import { canManageRegionalColaLive, hideRenewalReviewForUser } from '../../live/liveRenewalPermissions';
import { saveColaRules } from '../../live/liveAdminApi';
import { postRenewalMarkReviewed } from '../../services/liveApiAdapter';

export function RenewalWorkspace({
  c,
  v,
  user,
  db,
  work,
  editable,
  uiUid,
  persist,
  onColaNote,
  onToast,
  onColaDraftVersion,
  mode = 'preview',
  renewalApi,
  onRenewalRefresh,
  showColaSection = true,
  showUtilizationSection = true,
}: {
  c: PricingCase;
  v: Version;
  user: DemoUser;
  db: AppDatabase;
  work: WorkCopy;
  editable: boolean;
  uiUid: string;
  persist: () => void;
  onColaNote: () => void;
  onToast: (msg: string) => void;
  onColaDraftVersion?: (caseId: string, versionN: number) => void;
  mode?: 'preview' | 'live';
  renewalApi?: RenewalReviewApi | null;
  onRenewalRefresh?: () => void;
  showColaSection?: boolean;
  showUtilizationSection?: boolean;
}) {
  const live = mode === 'live';
  if (live && hideRenewalReviewForUser(user)) return null;
  const renewalCase = live ? c.oppType === TYPES[0] || isRenewal(c) : isRenewal(c);
  if (!renewalCase) return null;

  const master = resolveColaMaster(db, c);
  const masterPct = resolveMasterColaPct(master?.pct, renewalApi);
  const colaIdx = db.cola?.findIndex((r) => r.region === c.region) ?? -1;
  const canManageCola = live ? canManageRegionalColaLive(user) : adminAreas(uiUid).length > 0;
  const mandatoryCola = v.mandatoryCola || renewalApi?.mandatory_cola === true;
  const pct = resolveVersionColaPct(c, v, renewalApi);
  const defined = validRegionalPct(pct);
  const historical = !mandatoryCola;
  const review = renewalApi?.client_partner_review?.trim() || v.renewal?.review;
  const versionForTotals: Version = mandatoryCola
    ? {
        ...v,
        mandatoryCola: true,
        colaSnapshot: {
          region: v.colaSnapshot?.region ?? c.region ?? undefined,
          pct: defined ? pct : (v.colaSnapshot?.pct ?? null),
        },
      }
    : v;
  const t = totalsWithRenewalCola(c, versionForTotals, work, db);
  const colaAmount = 'colaAmount' in t ? t.colaAmount : null;
  const contractedWeeklyHours =
    c.sow != null && Number.isFinite(Number(c.sow))
      ? Number(c.sow)
      : numOrNull(renewalApi?.prior_sow_weekly_hours);
  const actualWeeklyHours =
    c.actual != null && Number.isFinite(Number(c.actual))
      ? Number(c.actual)
      : numOrNull(renewalApi?.actual_weekly_hours);
  const util = computeUtilization({
    contractedWeeklyHours,
    actualWeeklyHours,
  });
  const isCurrentVersion = v.n === latest(c).n;
  const [savingCola, setSavingCola] = useState(false);

  const saveLiveCola = useCallback(
    async (val: number | null) => {
      if (!live || !canManageCola || val == null || !Number.isFinite(val)) return;
      const row = db.cola?.[colaIdx];
      if (!row?.region) {
        onToast('Unknown region for COLA master update');
        return;
      }
      setSavingCola(true);
      try {
        await saveColaRules([
          {
            region: row.region,
            cola_pct: val,
            expected_cola_rule_id: null,
          },
        ]);
        onToast('Regional COLA updated. Saved version values are preserved.');
        onRenewalRefresh?.();
      } catch (e) {
        onToast(e instanceof Error ? e.message : 'COLA update failed');
      } finally {
        setSavingCola(false);
      }
    },
    [live, canManageCola, colaIdx, db.cola, onRenewalRefresh, onToast],
  );

  const markReviewedLive = useCallback(async () => {
    try {
      await postRenewalMarkReviewed(c.id);
      if (v.renewal) v.renewal.review = 'Reviewed';
      onToast('Client Partner review recorded.');
      onRenewalRefresh?.();
    } catch (e) {
      onToast(e instanceof Error ? e.message : 'Mark reviewed failed');
    }
  }, [c.id, onRenewalRefresh, onToast, v.renewal]);

  const statusBadge = util.statusLabel;
  const statusClass =
    util.status === 'unavailable' || util.status === 'invalid_contract'
      ? 'mu'
      : util.status === 'fully_utilized'
        ? 'ok'
        : 'wa';

  return (
    <div className="renewal-workspace">
      <div className="renewal-caption">
        <b>Renewal review</b>
        <span>
          {c.contractEndDate || renewalApi?.contract_end_date
            ? `SOW expires ${esc(String(c.contractEndDate || renewalApi?.contract_end_date).slice(0, 10))}`
            : 'SOW expiry date not available'}
        </span>
        {renewalApi?.salesforce_close_date ? (
          <span className="mu">
            {' '}
            · Salesforce Close Date {esc(String(renewalApi.salesforce_close_date).slice(0, 10))}
          </span>
        ) : c.expectedCloseDate ? (
          <span className="mu"> · Salesforce Close Date {esc(c.expectedCloseDate)}</span>
        ) : null}
      </div>
      <div className="renewal-tables">
        {showColaSection ? (
        <section className="renewal-table-card automatic-cola">
          <div className="cardh">
            <b>Regional COLA</b>
          </div>
          <table className="renewal-data">
            <tbody>
              <tr>
                <th>Region</th>
                <td>{esc(c.region)}</td>
              </tr>
              <tr>
                <th>Regional COLA %</th>
                <td>
                  {canManageCola && colaIdx >= 0 ? (
                    <input
                      type="number"
                      min={0}
                      max={100}
                      step={0.1}
                      disabled={live && savingCola}
                      aria-label="Regional COLA percentage"
                      defaultValue={masterPct ?? ''}
                      key={live ? `${c.id}-cola-${masterPct}` : `preview-cola-${colaIdx}`}
                      onBlur={(e) => {
                        const val = e.target.value === '' ? null : Number(e.target.value);
                        if (live) {
                          if (val != null) void saveLiveCola(val);
                          return;
                        }
                        const err = persistRegionalCola(
                          db,
                          colaIdx,
                          val,
                          persist,
                          `${user.name} (${user.role})`,
                          onColaDraftVersion,
                        );
                        if (err) onToast(err);
                        else if (val !== null) onToast('Regional COLA updated. Saved version values are preserved.');
                      }}
                    />
                  ) : (
                    <b>
                      {validRegionalPct(masterPct)
                        ? `${masterPct}%`
                        : masterPct === 0
                          ? '0%'
                          : 'Not configured'}
                    </b>
                  )}
                </td>
              </tr>
              <tr>
                <th>Percentage owner</th>
                <td>{esc((renewalApi?.master_owner as string) || master?.by || 'Admin / EVP')}</td>
              </tr>
              <tr>
                <th>Value saved with V{v.n}</th>
                <td>
                  <b>{defined ? `${pct}%` : 'Not configured'}</b>
                </td>
              </tr>
              <tr>
                <th>Calculation</th>
                <td>{colaCalculationLabel(mandatoryCola, defined ? pct : null)}</td>
              </tr>
              <tr>
                <th>Client Partner review</th>
                <td>
                  {esc(review || 'Not requested')}
                  {live &&
                    renewalApi?.can_mark_reviewed &&
                    review === 'Pending' &&
                    isCurrentVersion && (
                      <>
                        {' '}
                        <button type="button" className="btn sm" onClick={() => void markReviewedLive()}>
                          Mark reviewed
                        </button>
                      </>
                    )}
                  {!live &&
                    user.cls === 'cp' &&
                    user.name === c.cp &&
                    review === 'Pending' &&
                    isCurrentVersion && (
                      <>
                        {' '}
                        <button type="button" className="btn sm" onClick={() => markRenewalColaReviewed(db, c.id, user.name, persist)}>
                          Mark reviewed
                        </button>
                      </>
                    )}
                </td>
              </tr>
            </tbody>
          </table>
        </section>
        ) : null}
        {showUtilizationSection ? (
        <section className="renewal-table-card">
          <div className="cardh">
            <b>Utilization vs prior SOW</b>
            <span className={`bd ${statusClass}`}>{statusBadge}</span>
          </div>
          <table className="renewal-data">
            <tbody>
              <tr>
                <th>Contracted hours · prior SOW</th>
                <td>
                  {util.contractedWeeklyHours != null ? (
                    `${util.contractedWeeklyHours} h/week`
                  ) : (
                    <span className="mut">
                      {renewalApi?.utilization_unavailable_reason ||
                        'Not in PriceTrack_Dev — requires prior SOW utilization feed'}
                    </span>
                  )}
                </td>
              </tr>
              <tr>
                <th>Actual hours · resource system</th>
                <td>
                  {util.actualWeeklyHours != null ? (
                    `${util.actualWeeklyHours} h/week`
                  ) : (
                    <span className="mut">
                      {renewalApi?.utilization_unavailable_reason ||
                        'Not in PriceTrack_Dev — requires resource-system utilization feed'}
                    </span>
                  )}
                </td>
              </tr>
              <tr>
                <th>Utilization %</th>
                <td>{util.utilizationPct != null ? <b>{util.utilizationPct}%</b> : <span className="mut">—</span>}</td>
              </tr>
              <tr>
                <th>Additional resource requirements</th>
                <td>
                  {util.status === 'overutilized' && util.extraResources != null ? (
                    <>
                      <b>{util.extraResources}</b> FTE equivalent
                      {util.extraHours != null ? ` (+${util.extraHours} h/week)` : ''}
                      {util.roundingTbc ? <span className="bd mu"> Rounding TBC</span> : null}
                    </>
                  ) : util.status === 'underutilized' && util.shortfallHours != null ? (
                    <span className="mut">{util.shortfallHours} h/week below SOW — no extra resource</span>
                  ) : util.status === 'fully_utilized' ? (
                    <span className="mut">None</span>
                  ) : (
                    <span className="mut">—</span>
                  )}
                </td>
              </tr>
              <tr>
                <th>Decision</th>
                <td>{util.decision}</td>
              </tr>
              <tr>
                <th>Cost treatment</th>
                <td>{util.costTreatment}</td>
              </tr>
            </tbody>
          </table>
        </section>
        ) : null}
      </div>
      {!live ? (
        <div className="renewal-financial-snapshot" style={{ display: 'flex', gap: 16, flexWrap: 'wrap', padding: '8px 2px' }}>
          <span>
            <small>Renewal revenue (synthetic)</small>
            <br />
            <b>{t.rev == null ? 'Unavailable' : displayMoney(t.rev, mode)}</b>
          </span>
          <span>
            <small>Contribution margin</small>
            <br />
            <b>{t.cm == null ? 'Unavailable' : displayPcFraction(t.cm, mode)}</b>
          </span>
          <span>
            <small>COLA amount</small>
            <br />
            <b>{colaAmount == null ? '—' : displayMoney(colaAmount, mode)}</b>
          </span>
        </div>
      ) : null}
      {!live ? (
        <div className="renewal-actions">
          {editable && (
            <button type="button" className="btn sm" onClick={onColaNote}>
              Record COLA review note
            </button>
          )}
        </div>
      ) : null}
      {!live ? (
        <p className="mut" style={{ marginTop: 8, fontSize: 11 }}>
          Salesforce renewal tag → alert to Sales 3–4 months ahead {TBC}
        </p>
      ) : null}
    </div>
  );
}
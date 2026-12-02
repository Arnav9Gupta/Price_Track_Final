import { TBC, TYPES } from '../../domain/constants';
import { esc, money, pc } from '../../domain/format';
import { displayMoney, displayPcFraction } from '../../live/liveDisplay';
import { isRenewal } from '../../domain/deckHelpers';
import { adminAreas } from '../../domain/permissions';
import { resolveColaMaster, totalsWithRenewalCola, validRegionalPct } from '../../domain/renewalCola';
import type { AppDatabase, DemoUser, PricingCase, Version, WorkCopy } from '../../domain/types';
import { markRenewalColaReviewed, persistRegionalCola, requestRenewalColaException } from '../../preview/previewActions';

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
}) {
  const live = mode === 'live';
  const renewalCase = live ? c.oppType === TYPES[0] || isRenewal(c) : isRenewal(c);
  if (!renewalCase) return null;

  const sowKnown = c.sow != null && Number.isFinite(Number(c.sow));
  const actualKnown = c.actual != null && Number.isFinite(Number(c.actual));
  const gap = sowKnown && actualKnown ? Math.max(0, Number(c.actual) - Number(c.sow)) : null;
  const extra = gap != null ? gap / 40 : null;
  const master = resolveColaMaster(db, c);
  const colaIdx = db.cola?.findIndex((r) => r.region === c.region) ?? -1;
  const canManageCola = adminAreas(uiUid).length > 0;
  const pct = v.colaSnapshot?.pct;
  const defined = validRegionalPct(pct);
  const historical = !v.mandatoryCola;
  const review = v.renewal?.review;
  const t = totalsWithRenewalCola(c, v, work, db);
  const colaAmount = 'colaAmount' in t ? t.colaAmount : null;

  return (
    <div className="renewal-workspace">
      <div className="renewal-caption">
        <b>Renewal review</b>
        <span>Contract ends {esc(c.contractEndDate || c.expectedCloseDate || 'TBC')}</span>
      </div>
      <div className="renewal-tables">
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
                  {!live && canManageCola && colaIdx >= 0 ? (
                    <input
                      type="number"
                      min={0}
                      max={100}
                      step={0.1}
                      aria-label="Regional COLA percentage"
                      value={master?.pct ?? ''}
                      onChange={(e) => {
                        const val = e.target.value === '' ? null : Number(e.target.value);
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
                      {validRegionalPct(master?.pct)
                        ? `${master!.pct}%`
                        : 'Not configured'}
                    </b>
                  )}
                </td>
              </tr>
              <tr>
                <th>Percentage owner</th>
                <td>{esc(master?.by || (live ? 'Finance / Admin' : 'Admin / EVP'))}</td>
              </tr>
              <tr>
                <th>Value saved with V{v.n}</th>
                <td>
                  <b>{defined ? `${pct}%` : 'Not configured'}</b>
                </td>
              </tr>
              <tr>
                <th>Calculation</th>
                <td>
                  {historical
                    ? 'Historical calculation preserved.'
                    : defined
                      ? `Base revenue × ${(1 + (pct as number) / 100).toFixed(4).replace(/0+$/, '').replace(/\.$/, '')} before version discount`
                      : 'Revenue and margin unavailable until the regional percentage is configured.'}
                </td>
              </tr>
              <tr>
                <th>Client Partner review</th>
                <td>
                  {esc(review || 'Not requested')}
                  {user.cls === 'cp' && user.name === c.cp && review === 'Pending' && v.n === c.vs[c.vs.length - 1]?.n && (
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
        <section className="renewal-table-card">
          <div className="cardh">
            <b>Utilization vs prior SOW</b>
            <span className={`bd ${gap == null ? 'mu' : gap ? 'wa' : 'ok'}`}>
              {gap == null ? 'Data pending' : gap ? 'Resource review' : 'Within SOW'}
            </span>
          </div>
          <table className="renewal-data">
            <tbody>
              <tr>
                <th>Contracted hours · prior SOW</th>
                <td>
                  {sowKnown ? (
                    `${c.sow} h/week`
                  ) : (
                    <span className="mut">
                      Not in PriceTrack_Dev — requires prior SOW utilization feed
                    </span>
                  )}
                </td>
              </tr>
              <tr>
                <th>Actual hours · resource system</th>
                <td>
                  {actualKnown ? (
                    `${c.actual} h/week`
                  ) : (
                    <span className="mut">
                      Not in PriceTrack_Dev — requires resource-system utilization feed
                    </span>
                  )}
                </td>
              </tr>
              <tr>
                <th>Extra resources</th>
                <td>
                  {extra == null ? (
                    <span className="mut">—</span>
                  ) : (
                    <>
                      <b>{extra}</b>
                      {!Number.isInteger(extra) ? <span className="bd mu"> Rounding TBC</span> : null}
                    </>
                  )}
                </td>
              </tr>
              <tr>
                <th>Decision</th>
                <td>
                  {gap == null
                    ? 'Utilization review pending verified SOW and actual hours.'
                    : gap
                      ? `Tech COE alerted: review adding ${extra} additional resource equivalent${extra === 1 ? '' : 's'}.`
                      : 'No change to the existing resource plan.'}
                </td>
              </tr>
              <tr>
                <th>Cost treatment</th>
                <td>
                  {gap == null ? (
                    <span className="mut">Pending utilization comparison</span>
                  ) : gap ? (
                    'Review cost impact before applying COLA or staffing changes.'
                  ) : (
                    'No extra cost allocation required for utilization gap.'
                  )}
                </td>
              </tr>
            </tbody>
          </table>
        </section>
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
      <div className="renewal-actions">
        {!live && ['cp', 'est'].includes(user.cls) && editable && (
          <button
            type="button"
            className="btn"
            onClick={() => onToast(requestRenewalColaException(db, c.id, user, persist))}
          >
            Request COLA exception
          </button>
        )}
        {!live && editable && (
          <button type="button" className="btn sm" onClick={onColaNote}>
            Record COLA review note
          </button>
        )}
        {v.renewal?.exception?.status === 'Pending' && (
          <span className="bd wa">No-COLA exception pending · BU Head decision required</span>
        )}
      </div>
      <p className="mut" style={{ marginTop: 8, fontSize: 11 }}>
        Salesforce renewal tag → alert to Sales 3–4 months ahead {TBC}
      </p>
    </div>
  );
}
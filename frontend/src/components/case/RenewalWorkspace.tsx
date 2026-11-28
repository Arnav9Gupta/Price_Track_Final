import { TBC } from '../../domain/constants';
import { esc, money, pc } from '../../domain/format';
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
}) {
  if (!isRenewal(c)) return null;
  const gap = Math.max(0, Number(c.actual) - Number(c.sow));
  const extra = gap / 40;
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
                  {canManageCola && colaIdx >= 0 ? (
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
                    <b>{validRegionalPct(master?.pct) ? `${master!.pct}%` : 'Not configured'}</b>
                  )}
                </td>
              </tr>
              <tr>
                <th>Percentage owner</th>
                <td>{esc(master?.by || 'Admin / EVP')}</td>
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
            <span className={`bd ${gap ? 'wa' : 'ok'}`}>{gap ? 'Resource review' : 'Within SOW'}</span>
          </div>
          <table className="renewal-data">
            <tbody>
              <tr>
                <th>Contracted hours · prior SOW</th>
                <td>{c.sow} h/week</td>
              </tr>
              <tr>
                <th>Actual hours · resource system</th>
                <td>{c.actual} h/week</td>
              </tr>
              <tr>
                <th>Extra resources</th>
                <td>
                  <b>{extra}</b>
                  {!Number.isInteger(extra) ? <span className="bd mu"> Rounding TBC</span> : null}
                </td>
              </tr>
              <tr>
                <th>Decision</th>
                <td>
                  {gap
                    ? `Tech COE alerted: review adding ${extra} additional resource equivalent${extra === 1 ? '' : 's'}.`
                    : 'No change to the existing resource plan.'}
                </td>
              </tr>
            </tbody>
          </table>
        </section>
      </div>
      <div className="renewal-financial-snapshot" style={{ display: 'flex', gap: 16, flexWrap: 'wrap', padding: '8px 2px' }}>
        <span>
          <small>Renewal revenue (synthetic)</small>
          <br />
          <b>{t.rev == null ? 'Unavailable' : money(t.rev)}</b>
        </span>
        <span>
          <small>Contribution margin</small>
          <br />
          <b>{t.cm == null ? 'Unavailable' : pc(t.cm)}</b>
        </span>
        <span>
          <small>COLA amount</small>
          <br />
          <b>{colaAmount == null ? '—' : money(colaAmount)}</b>
        </span>
      </div>
      <div className="renewal-actions">
        {['cp', 'est'].includes(user.cls) && editable && (
          <button
            type="button"
            className="btn"
            onClick={() => onToast(requestRenewalColaException(db, c.id, user, persist))}
          >
            Request COLA exception
          </button>
        )}
        {editable && (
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
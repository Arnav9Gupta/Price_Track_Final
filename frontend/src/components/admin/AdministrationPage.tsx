import { USERS, USER_SCOPE } from '../../domain/constants';
import { costMasterKey, lookup } from '../../domain/calc';
import { adminAreas, adminEdit, canEditMasterCost, costOk } from '../../domain/permissions';
import { setMasterCost } from '../../preview/previewActions';
import { CATS, EXPS } from '../../domain/constants';
import { esc, fT, rt } from '../../domain/format';
import { buildAuditCsv } from '../../domain/caseExport';
import { assignCaseField, recordMockImport } from '../../preview/previewActions';
import { usePreview } from '../../preview/PreviewContext';
import { useAppData } from '../../context/AppDataContext';
import { LiveAdministrationWorkspace } from './LiveAdministrationWorkspace';
import { fetchSession } from '../../services/liveApiAdapter';
import { personaUidForEmail } from '../../live/localDevPersonas';

export function AdministrationPage() {
  const ctx = useAppData();
  const refreshLiveCola = ctx.refreshLiveCola;
  const preview = usePreview();
  const mode = ctx.mode;
  const ui = mode === 'live' ? ctx.ui : preview.ui;
  const setUi = mode === 'live' ? ctx.setUi : preview.setUi;
  const db = mode === 'live' ? ctx.db : preview.db;
  const setDb = mode === 'live' ? ctx.setDb : preview.setDb;
  const user = mode === 'live' ? ctx.user : preview.user;
  const deckBack = mode === 'live' ? ctx.deckBack : preview.deckBack;
  const liveAdminAreas = ctx.liveAdminAreas;
  const areas =
    mode === 'live' ? (liveAdminAreas ?? []) : adminAreas(preview.ui.uid);
  const area = ui.adm && areas.includes(ui.adm) ? ui.adm : areas[0];
  const ed = adminEdit(mode === 'live' ? user.id : preview.ui.uid);

  if (mode === 'live') {
    if (!areas.length) {
      return <div className="note">Administration is not available for this identity.</div>;
    }
    return (
      <>
        <button type="button" className="btn deck-back" title="Return to previous screen" onClick={() => deckBack()}>
          ← Back
        </button>
        <div className="pt-admin-header">
          <div className="eyebrow">Workspace settings</div>
          <h1>Administration</h1>
        </div>
        <div className="note" style={{ marginBottom: 8 }}>
          Read-only workspace for {user.name}. Values come from PriceTrack_Dev and sandbox_project-track.
        </div>
        <div className="adm">
          <nav aria-label="Settings menu">
            {areas.map((a) => (
              <button
                key={a}
                type="button"
                className={a === area ? 'on' : ''}
                onClick={() => setUi({ adm: a, csvPreview: null })}
              >
                {a}
              </button>
            ))}
            <div className="mut" style={{ padding: 6, fontSize: 10.5 }}>
              Settings navigation only — not case sub-tabs.
            </div>
          </nav>
          <div className="pt-admin-card" style={{ flex: 1, minWidth: 0 }}>
            <div className="tw">
              <LiveAdministrationWorkspace
                area={area}
                onFinancialSaved={async () => {
                  if (mode !== 'live') return;
                  const session = await fetchSession();
                  const uid = personaUidForEmail(session.email);
                  if (!uid) return;
                  setDb((d) => ({
                    ...d,
                    costPerm: { ...d.costPerm, [uid]: session.financial_permission === true },
                  }));
                }}
                onColaSaved={() => {
                  if (mode !== 'live' || !refreshLiveCola) return;
                  void refreshLiveCola();
                }}
              />
            </div>
          </div>
        </div>
      </>
    );
  }

  if (!areas.length) {
    return <div className="note">Administration is not available for this identity.</div>;
  }

  const persist = () => setDb((d) => d);
  let body: React.ReactNode = null;

  if (area === 'Users & Access') {
    body = (
      <>
        <div className="note i" style={{ marginBottom: 8 }}>
          Financial permission is independent of job title — the Admin is <b>not</b> granted cost access by default.
        </div>
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Role</th>
              <th>Simulated scope</th>
              <th>Financial permission</th>
            </tr>
          </thead>
          <tbody>
            {USERS.map((u) => (
              <tr key={u.id}>
                <td>{u.name}</td>
                <td>{u.role}</td>
                <td>{USER_SCOPE[u.cls]}</td>
                <td>
                  {u.cls === 'hr' ? (
                    <span className="mut">Never (HR)</span>
                  ) : (
                    <label>
                      <input
                        type="checkbox"
                        checked={!!db.costPerm[u.id]}
                        disabled={!ed}
                        onChange={(e) => setDb((d) => ({ ...d, costPerm: { ...d.costPerm, [u.id]: e.target.checked } }))}
                      />{' '}
                      <span className={`pt-access-chip ${db.costPerm[u.id] ? 'granted' : 'not-granted'}`}>
                        {db.costPerm[u.id] ? 'Granted' : 'Not granted'}
                      </span>
                    </label>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </>
    );
  } else if (area === 'Assignments') {
    body = (
      <>
        <div className="note i" style={{ marginBottom: 8 }}>
          Single Tech COE owner and BU Head. Assignment changes apply to future submissions.
        </div>
        <table>
          <thead>
            <tr>
              <th>Case</th>
              <th>Tech COE (single owner)</th>
              <th>BU Head</th>
            </tr>
          </thead>
          <tbody>
            {db.cases.map((c) => (
              <tr key={c.id}>
                <td>{c.id}</td>
                <td>
                  <select
                    className="in"
                    disabled={!ed}
                    aria-label={`est for ${c.id}`}
                    value={c.est}
                    onChange={(e) => assignCaseField(db, c.id, 'est', e.target.value, persist)}
                  >
                    <option value="">Not assigned</option>
                    {USERS.filter((u) => u.cls === 'est').map((u) => (
                      <option key={u.id} value={u.name}>
                        {u.name}
                      </option>
                    ))}
                  </select>
                </td>
                <td>
                  <select
                    className="in"
                    disabled={!ed}
                    aria-label={`bur for ${c.id}`}
                    value={c.bur}
                    onChange={(e) => assignCaseField(db, c.id, 'bur', e.target.value, persist)}
                  >
                    <option value="">Not assigned</option>
                    {USERS.filter((u) => u.id === 'neha').map((u) => (
                      <option key={u.id} value={u.name}>
                        {u.name}
                      </option>
                    ))}
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </>
    );
  } else if (area === 'Pricing Master') {
    body = costOk(user, db) ? (
      <>
        <div className="note" style={{ marginBottom: 8 }}>
          Synthetic master rates (demo). A missing combination is deliberate: Offshore · AI/ML · Principal · 10+ yrs.
        </div>
        {(db.cola?.length ?? 0) > 0 && (
          <div className="path-panel" style={{ marginBottom: 12 }}>
            <h3>COLA · Finance-owned regional table</h3>
            <p>Rates are synthetic examples, updated annually. Editing here never changes a saved pricing version.</p>
            <table>
              <thead>
                <tr>
                  <th>Region</th>
                  <th>COLA %</th>
                  <th>Set by</th>
                  <th>Effective date</th>
                  <th>Annual update</th>
                </tr>
              </thead>
              <tbody>
                {db.cola!.map((r, i) => (
                  <tr key={r.region}>
                    <td>{r.region}</td>
                    <td>
                      <input
                        type="number"
                        min={0}
                        max={100}
                        value={r.pct ?? ''}
                        disabled={!ed}
                        aria-label={`COLA for ${r.region}`}
                        onChange={(e) =>
                          setDb((d) => {
                            const cola = [...(d.cola || [])];
                            cola[i] = { ...cola[i], pct: e.target.value === '' ? null : Number(e.target.value), by: 'Asha Verma (Admin)' };
                            return { ...d, cola, adminLog: [...d.adminLog, `COLA ${r.region} updated ${new Date().toISOString()}`] };
                          })
                        }
                      />
                    </td>
                    <td>{r.by}</td>
                    <td>{r.effective}</td>
                    <td>{r.annual}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {canEditMasterCost(user.id) ? (
          <>
            <p className="mut">Hourly costs · editable by Admin and EVP. Submitted versions preserve their saved costs.</p>
            <label>
              Delivery location{' '}
              <select
                className="in"
                aria-label="Master cost delivery location"
                value={ui.masterSide || 'Onshore'}
                onChange={(e) => setUi({ masterSide: e.target.value as 'Onshore' | 'Offshore' })}
              >
                <option value="Onshore">Onshore</option>
                <option value="Offshore">Offshore</option>
              </select>
            </label>
            <div className="tw master-cost-table">
              <table>
                <thead>
                  <tr>
                    <th>Category</th>
                    <th>Role</th>
                    <th>Experience</th>
                    <th>Cost $/hr</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(CATS).flatMap(([category, roles]) =>
                    roles.flatMap((role) =>
                      EXPS.map((exp) => {
                        const side = ui.masterSide || 'Onshore';
                        const key = costMasterKey(side, category, role, exp);
                        const value = db.costMaster?.[key]?.cost ?? lookup(side, category, role, exp, db)?.cost;
                        return (
                          <tr key={key}>
                            <td>{category}</td>
                            <td>{role}</td>
                            <td>{exp}</td>
                            <td className="r">
                              <input
                                type="number"
                                min={0}
                                step="any"
                                defaultValue={value ?? ''}
                                aria-label={`${category} ${role} ${exp} cost`}
                                data-key={key}
                                onBlur={(e) => {
                                  const n = Number(e.target.value);
                                  if (!n) return;
                                  const err = setMasterCost(db, key, n, user.name, persist);
                                  if (err) alert(err);
                                }}
                              />
                            </td>
                          </tr>
                        );
                      }),
                    ),
                  )}
                </tbody>
              </table>
            </div>
          </>
        ) : null}
        <table>
          <thead>
            <tr>
              <th>Category</th>
              <th>Role</th>
              <th>Experience</th>
              <th className="r">Onshore cost $/hr</th>
              <th className="r">Offshore rate per hour ($)</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(CATS).flatMap(([cat, roles]) =>
              roles.flatMap((role) =>
                EXPS.map((exp) => {
                  const off = lookup('Offshore', cat, role, exp);
                  const on = lookup('Onshore', cat, role, exp);
                  return (
                    <tr key={cat + role + exp}>
                      <td>{cat}</td>
                      <td>{role}</td>
                      <td>{exp}</td>
                      <td className="r">{on ? rt(on.v!.c1!) : '—'}</td>
                      <td className="r">{off ? rt(off.v!.rph!) : <span className="miss">Missing</span>}</td>
                    </tr>
                  );
                }),
              ),
            )}
          </tbody>
        </table>
      </>
    ) : (
      <div className="note e">
        Restricted master data. Your identity has no financial permission — Admin access does not include rates.
      </div>
    );
  } else if (area === 'Approval Policy') {
    body = (
      <>
        {!ed && <div className="note" style={{ marginBottom: 8 }}>Read-only governance view.</div>}
        <p className="mut">Value basis: Salesforce opportunity amount in USD. Exactly $250,000 and $1,000,000 use the middle band.</p>
        <table className="approval-policy-table">
          <thead>
            <tr>
              <th>Opportunity value</th>
              <th>GM condition</th>
              <th>Required approval sequence</th>
            </tr>
          </thead>
          <tbody>
            {[
              ['Below $250,000', 'Any GM', 'Sales Lead'],
              ['$250,000–$1,000,000', 'GM ≥ 50%', 'BU Head → Sales Lead'],
              ['$250,000–$1,000,000', 'GM < 50%', 'BU Head → Sales Lead → EVP'],
              ['Above $1,000,000', 'Any GM', 'BU Head → Sales Lead → EVP'],
            ].map((row) => (
              <tr key={row[0] + row[2]}>
                {row.map((c) => (
                  <td key={c}>{c}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        <div style={{ marginTop: 12 }}>
          <p className="mut">CM margin floor (demo):</p>
          <label>
            BU threshold %
            <input
              className="in"
              style={{ width: 60 }}
              type="number"
              disabled={!ed}
              value={(db.policy.cm * 100).toFixed(1)}
              onChange={(e) =>
                setDb((d) => ({
                  ...d,
                  policy: { ...d.policy, cm: (+e.target.value || 0) / 100, v: d.policy.v + 1 },
                }))
              }
            />
          </label>
          <label style={{ marginLeft: 12 }}>
            Finance %
            <input
              className="in"
              style={{ width: 60 }}
              type="number"
              disabled={!ed}
              value={((db.policy.finance ?? 0.35) * 100).toFixed(1)}
              onChange={(e) =>
                setDb((d) => ({
                  ...d,
                  policy: { ...d.policy, finance: (+e.target.value || 0) / 100, v: d.policy.v + 1 },
                }))
              }
            />
          </label>
          <label style={{ marginLeft: 12 }}>
            CEO %
            <input
              className="in"
              style={{ width: 60 }}
              type="number"
              disabled={!ed}
              value={((db.policy.ceo ?? 0.25) * 100).toFixed(1)}
              onChange={(e) =>
                setDb((d) => ({
                  ...d,
                  policy: { ...d.policy, ceo: (+e.target.value || 0) / 100, v: d.policy.v + 1 },
                }))
              }
            />
          </label>
        </div>
        <h4 style={{ marginTop: 16 }}>Historical submissions keep their policy snapshot</h4>
        <table>
          <thead>
            <tr>
              <th>Case</th>
              <th>Route</th>
              <th>Snapshot used</th>
              <th>Current config</th>
            </tr>
          </thead>
          <tbody>
            {db.cases
              .filter((c) => c.route)
              .map((c) => (
                <tr key={c.id}>
                  <td>{c.id}</td>
                  <td>{c.route!.pol}</td>
                  <td>{c.route!.snap}</td>
                  <td>{c.route!.snap === 'Policy demo v' + db.policy.v ? 'same' : 'changed — applies to new submissions only'}</td>
                </tr>
              ))}
          </tbody>
        </table>
      </>
    );
  } else if (area === 'Data Import') {
    body = (
      <>
        <div className="note" style={{ marginBottom: 8 }}>
          Configuration only — no live connection. Salesforce and workbook imports are not connected in this wireframe.
        </div>
        <button type="button" className="btn" disabled={!ed} onClick={() => recordMockImport(db, persist, user.name)}>
          Record mock import (local log only)
        </button>
        <div className="tw" style={{ marginTop: 8, padding: 8 }}>
          {db.importLog.length ? db.importLog.map((x) => <div key={x}>{esc(x)}</div>) : <span className="mut">No mock imports recorded.</span>}
        </div>
      </>
    );
  } else if (area === 'System Status') {
    body = (
      <table>
        <thead>
          <tr>
            <th>Component</th>
            <th>Status</th>
            <th>Kind</th>
          </tr>
        </thead>
        <tbody>
          {[
            ['Salesforce source adapter', 'Not connected — synthetic fixture (Preview)', 'Live connection (pending)'],
            ['FastAPI backend', 'Not used in Preview Mode', 'Live connection (pending)'],
            ['SQL Server', 'Not connected in Preview Mode', 'Live connection (pending)'],
            ['Workbook master rates', 'Synthetic fixture loaded', 'Configuration'],
            ['Project Track handoff', 'Out of scope for this delivery', '—'],
            ['Notifications', 'In-app only; no email', 'Configuration'],
          ].map(([a, b, k]) => (
            <tr key={a}>
              <td>{a}</td>
              <td>{b}</td>
              <td>{k}</td>
            </tr>
          ))}
        </tbody>
      </table>
    );
  } else if (area === 'Audit') {
    const events = db.cases
      .flatMap((c) => c.ev.map((e) => ({ ...e, caseId: c.id })))
      .sort((a, b) => b.ts.localeCompare(a.ts))
      .slice(0, 60);
    body = (
      <>
        <div className="note i" style={{ marginBottom: 8 }}>
          Read-only events, decisions, actor and timestamp. Cost values never appear in history.
        </div>
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>Case</th>
              <th>Actor</th>
              <th>Event</th>
              <th>Detail</th>
            </tr>
          </thead>
          <tbody>
            {events.map((e, i) => (
              <tr key={i}>
                <td>{fT(e.ts)}</td>
                <td>{e.caseId}</td>
                <td>{esc(e.who)}</td>
                <td>
                  {esc(e.type)} {e.v}
                </td>
                <td style={{ whiteSpace: 'normal' }}>{esc(e.txt)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <button
          type="button"
          className="btn"
          style={{ marginTop: 6 }}
          onClick={() => setUi({ csvPreview: buildAuditCsv(db) })}
        >
          Export audit CSV (permission-gated)
        </button>
        {ui.csvPreview && ui.page === 'admin' && (
          <pre className="note" style={{ marginTop: 8, maxHeight: 200, overflow: 'auto', fontSize: 11 }}>
            {ui.csvPreview}
          </pre>
        )}
      </>
    );
  } else {
    body = <p className="mut">Unknown admin section.</p>;
  }

  return (
    <>
      <div className="pt-admin-header">
        <div className="eyebrow">Workspace settings</div>
        <h1>Administration</h1>
      </div>
      {!ed && <div className="note" style={{ marginBottom: 8 }}>Read-only governance view for {user.name}.</div>}
      <div className="adm">
        <nav aria-label="Settings menu">
          {areas.map((a) => (
            <button key={a} type="button" className={a === area ? 'on' : ''} onClick={() => setUi({ adm: a, csvPreview: null })}>
              {a}
            </button>
          ))}
          <div className="mut" style={{ padding: 6, fontSize: 10.5 }}>
            Settings navigation only — not case sub-tabs.
          </div>
        </nav>
        <div className="pt-admin-card" style={{ flex: 1, minWidth: 0 }}>
          <div className="tw">{body}</div>
        </div>
      </div>
    </>
  );
}
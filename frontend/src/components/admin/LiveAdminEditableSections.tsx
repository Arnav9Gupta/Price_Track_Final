import { useCallback, useEffect, useMemo, useState } from 'react';
import { esc } from '../../domain/format';
import { displayGmRatio, displayRate, displayPctWhole } from '../../live/liveDisplay';
import {
  fetchAssignments,
  fetchPricingMaster,
  fetchUsersAccess,
  saveAssignments,
  saveColaRules,
  saveFinancialPermissions,
  saveMasterRates,
  saveVerticalGmMaster,
  fetchVerticalGmMaster,
  type AssignmentsPayload,
  type PricingMasterPayload,
  type UsersAccessPayload,
  type VerticalGmMasterPayload,
} from '../../live/liveAdminApi';

function FinancialPermissionCell({ state }: { state: 'granted' | 'not_granted' | 'never_hr' }) {
  if (state === 'never_hr') return <span className="mut">Never (HR)</span>;
  const granted = state === 'granted';
  return (
    <span className={`pt-access-chip ${granted ? 'granted' : 'not-granted'}`}>
      {granted ? 'Granted' : 'Not granted'}
    </span>
  );
}

export function LiveUsersAccessEditor({ onSaved }: { onSaved?: () => void }) {
  const [data, setData] = useState<UsersAccessPayload | null>(null);
  const [draft, setDraft] = useState<Record<string, boolean>>({});
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    void fetchUsersAccess()
      .then((payload) => {
        setData(payload);
        const initial: Record<string, boolean> = {};
        payload.users.forEach((u) => {
          if (u.financial_permission !== 'never_hr') initial[u.user_id] = u.financial_permission === 'granted';
        });
        setDraft(initial);
      })
      .catch((e) => setError(e instanceof Error ? e.message : 'Load failed'));
  }, []);

  const dirty = useMemo(() => {
    if (!data) return false;
    return data.users.some((u) => {
      if (u.financial_permission === 'never_hr') return false;
      const now = draft[u.user_id] ?? false;
      const was = u.financial_permission === 'granted';
      return now !== was;
    });
  }, [data, draft]);

  if (!data && !error) return <p className="mut">Loading…</p>;
  if (error) return <div className="note e">{esc(error)}</div>;

  return (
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
          {data!.users.map((u) => (
            <tr key={u.user_id}>
              <td>{esc(u.name)}</td>
              <td>{esc(u.role)}</td>
              <td>{esc(u.scope)}</td>
              <td>
                {u.financial_permission === 'never_hr' ? (
                  <FinancialPermissionCell state="never_hr" />
                ) : data!.can_edit ? (
                  <label>
                    <input
                      type="checkbox"
                      checked={!!draft[u.user_id]}
                      onChange={(e) => setDraft((prev) => ({ ...prev, [u.user_id]: e.target.checked }))}
                    />{' '}
                    <FinancialPermissionCell state={draft[u.user_id] ? 'granted' : 'not_granted'} />
                  </label>
                ) : (
                  <FinancialPermissionCell state={u.financial_permission} />
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {data!.can_edit ? (
        <div style={{ marginTop: 10, display: 'flex', gap: 8 }}>
          <button
            type="button"
            className="btn p"
            disabled={!dirty || saving}
            onClick={async () => {
              setSaving(true);
              setError('');
              try {
                const updates = data!.users
                  .filter((u) => u.financial_permission !== 'never_hr')
                  .filter((u) => (draft[u.user_id] ?? false) !== (u.financial_permission === 'granted'))
                  .map((u) => ({ user_id: u.user_id, granted: !!draft[u.user_id] }));
                await saveFinancialPermissions(updates);
                const refreshed = await fetchUsersAccess();
                setData(refreshed);
                refreshed.users.forEach((u) => {
                  if (u.financial_permission !== 'never_hr') {
                    setDraft((prev) => ({ ...prev, [u.user_id]: u.financial_permission === 'granted' }));
                  }
                });
                onSaved?.();
              } catch (e) {
                setError(e instanceof Error ? e.message : 'Save failed');
              } finally {
                setSaving(false);
              }
            }}
          >
            Save changes
          </button>
          <button
            type="button"
            className="btn"
            disabled={saving}
            onClick={() => {
              const initial: Record<string, boolean> = {};
              data!.users.forEach((u) => {
                if (u.financial_permission !== 'never_hr') initial[u.user_id] = u.financial_permission === 'granted';
              });
              setDraft(initial);
            }}
          >
            Cancel
          </button>
        </div>
      ) : null}
    </>
  );
}

export function LiveAssignmentsEditor({ onSaved }: { onSaved?: () => void }) {
  const [data, setData] = useState<AssignmentsPayload | null>(null);
  const [draft, setDraft] = useState<Record<string, { tech?: string; bu?: string }>>({});
  const [error, setError] = useState('');
  const [confirmPending, setConfirmPending] = useState(false);
  const [saving, setSaving] = useState(false);

  const load = () =>
    fetchAssignments()
      .then((payload) => {
        setData(payload);
        const next: Record<string, { tech?: string; bu?: string }> = {};
        payload.cases.forEach((c) => {
          next[c.case_id] = { tech: c.tech_coe_name ?? '', bu: c.bu_head_name ?? '' };
        });
        setDraft(next);
      })
      .catch((e) => setError(e instanceof Error ? e.message : 'Load failed'));

  useEffect(() => {
    void load();
  }, []);

  const nameToId = (name: string, pool: { user_id: string; name: string }[]) =>
    pool.find((p) => p.name === name)?.user_id;

  if (!data && !error) return <p className="mut">Loading…</p>;
  if (error && !data) return <div className="note e">{esc(error)}</div>;

  return (
    <>
      <div className="note i" style={{ marginBottom: 8 }}>
        Single Tech COE owner and BU Head. Client Partner and Sales assignments are unchanged in SQL.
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
          {data!.cases.map((c) => (
            <tr key={c.case_id}>
              <td>{esc(c.case_display_id || `PC-${c.proposal_number ?? '—'}`)}</td>
              <td>
                {data!.can_edit ? (
                  <select
                    className="in"
                    value={draft[c.case_id]?.tech ?? ''}
                    onChange={(e) =>
                      setDraft((prev) => ({ ...prev, [c.case_id]: { ...prev[c.case_id], tech: e.target.value } }))
                    }
                  >
                    <option value="">Not assigned</option>
                    {(data!.tech_coe_candidates ?? []).map((p) => (
                      <option key={p.user_id} value={p.name}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                ) : (
                  esc(c.tech_coe_name || 'Not assigned')
                )}
              </td>
              <td>
                {data!.can_edit ? (
                  <select
                    className="in"
                    value={draft[c.case_id]?.bu ?? ''}
                    onChange={(e) =>
                      setDraft((prev) => ({ ...prev, [c.case_id]: { ...prev[c.case_id], bu: e.target.value } }))
                    }
                  >
                    <option value="">Not assigned</option>
                    {(data!.bu_head_candidates ?? []).map((p) => (
                      <option key={p.user_id} value={p.name}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                ) : (
                  esc(c.bu_head_name || 'Not assigned')
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {data!.can_edit ? (
        <div style={{ marginTop: 10, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <label className="mut" style={{ width: '100%' }}>
            <input type="checkbox" checked={confirmPending} onChange={(e) => setConfirmPending(e.target.checked)} /> I
            confirm reassignment despite any pending approval tasks (when applicable).
          </label>
          <button
            type="button"
            className="btn p"
            disabled={saving}
            onClick={async () => {
              setSaving(true);
              setError('');
              try {
                const rows = data!.cases.map((c) => ({
                  case_id: c.case_id,
                  tech_coe_user_id: nameToId(draft[c.case_id]?.tech ?? '', data!.tech_coe_candidates ?? []),
                  bu_head_user_id: nameToId(draft[c.case_id]?.bu ?? '', data!.bu_head_candidates ?? []),
                }));
                await saveAssignments(rows, confirmPending);
                await load();
                onSaved?.();
              } catch (e) {
                setError(e instanceof Error ? e.message : 'Save failed');
              } finally {
                setSaving(false);
              }
            }}
          >
            Save changes
          </button>
          <button type="button" className="btn" disabled={saving} onClick={() => void load()}>
            Cancel
          </button>
        </div>
      ) : null}
      {error && data ? <div className="note e" style={{ marginTop: 8 }}>{esc(error)}</div> : null}
    </>
  );
}

export function LivePricingMasterEditor({ onColaSaved }: { onColaSaved?: () => void }) {
  const [side, setSide] = useState<'Onshore' | 'Offshore'>('Onshore');
  const [data, setData] = useState<PricingMasterPayload | null>(null);
  const [rateDraft, setRateDraft] = useState<Record<string, string>>({});
  const [priceDraft, setPriceDraft] = useState<Record<string, string>>({});
  const [colaDraft, setColaDraft] = useState<Record<string, string>>({});
  const [colaRuleIds, setColaRuleIds] = useState<Record<string, string | null>>({});
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  const load = (deliverySide: 'Onshore' | 'Offshore') =>
    fetchPricingMaster(deliverySide)
      .then((payload) => {
        setData(payload);
        const rates: Record<string, string> = {};
        const prices: Record<string, string> = {};
        payload.rates.forEach((r) => {
          const key = `${r.category}|${r.role}|${r.experience}`;
          rates[key] = r.cost_per_hour ?? '';
          prices[key] = r.price_per_hour ?? '';
        });
        setRateDraft(rates);
        setPriceDraft(prices);
        const cola: Record<string, string> = {};
        const ids: Record<string, string | null> = {};
        payload.cola.forEach((r) => {
          if (r.region) {
            cola[r.region] = r.cola_pct != null ? String(r.cola_pct) : '';
            ids[r.region] = r.cola_rule_id ?? null;
          }
        });
        setColaDraft(cola);
        setColaRuleIds(ids);
      })
      .catch((e) => setError(e instanceof Error ? e.message : 'Load failed'));

  useEffect(() => {
    void load(side);
  }, [side]);

  if (!data && !error) return <p className="mut">Loading…</p>;
  if (error && !data) return <div className="note e">{esc(error)}</div>;

  return (
    <>
      {!data!.can_edit ? (
        <div className="note e" style={{ marginBottom: 8 }}>
          Run <code>local_dev_admin_edit_schema.sql</code> in SSMS to enable editable master rates.
        </div>
      ) : null}
      <label>
        Delivery location{' '}
        <select className="in" value={side} onChange={(e) => setSide(e.target.value as 'Onshore' | 'Offshore')}>
          <option value="Onshore">Onshore</option>
          <option value="Offshore">Offshore</option>
        </select>
      </label>
      <div className="tw master-cost-table" style={{ marginTop: 8 }}>
        <table>
          <thead>
            <tr>
              <th>Category</th>
              <th>Role</th>
              <th>Experience</th>
              <th>Cost $/hr</th>
              <th>Price $/hr</th>
            </tr>
          </thead>
          <tbody>
            {data!.rates.map((r) => {
              const key = `${r.category}|${r.role}|${r.experience}`;
              return (
                <tr key={key}>
                  <td>{esc(r.category)}</td>
                  <td>{esc(r.role)}</td>
                  <td>{esc(r.experience)}</td>
                  <td className="r">
                    {data!.can_edit ? (
                      <input
                        className="in"
                        type="number"
                        min={0}
                        step="any"
                        value={rateDraft[key] ?? ''}
                        onChange={(e) => setRateDraft((prev) => ({ ...prev, [key]: e.target.value }))}
                      />
                    ) : (
                      r.cost_per_hour != null
                        ? displayRate(Number(r.cost_per_hour), 'live')
                        : '—'
                    )}
                  </td>
                  <td className="r">
                    {data!.can_edit ? (
                      <input
                        className="in"
                        type="number"
                        min={0}
                        step="any"
                        value={priceDraft[key] ?? ''}
                        onChange={(e) => setPriceDraft((prev) => ({ ...prev, [key]: e.target.value }))}
                      />
                    ) : (
                      r.price_per_hour != null
                        ? displayRate(Number(r.price_per_hour), 'live')
                        : '—'
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {data!.can_edit ? (
        <SaveRateButtons
          saving={saving}
          onSave={async () => {
            setSaving(true);
            setError('');
            try {
              const rates = data!.rates.map((r) => {
                const key = `${r.category}|${r.role}|${r.experience}`;
                return {
                  category: r.category,
                  role: r.role,
                  experience: r.experience,
                  cost_per_hour: rateDraft[key]?.trim() ? rateDraft[key].trim() : null,
                  price_per_hour: priceDraft[key]?.trim() ? priceDraft[key].trim() : null,
                };
              });
              await saveMasterRates(side, rates);
              await load(side);
            } catch (e) {
              setError(e instanceof Error ? e.message : 'Save failed');
            } finally {
              setSaving(false);
            }
          }}
          onCancel={() => void load(side)}
        />
      ) : null}
      <h4 style={{ marginTop: 16 }}>Regional COLA</h4>
      <table>
        <thead>
          <tr>
            <th>Region</th>
            <th>COLA %</th>
            <th>Set by</th>
          </tr>
        </thead>
        <tbody>
          {(data!.cola.length ? data!.cola : [{ region: 'India', cola_pct: null, set_by: 'Finance / Admin' }, { region: 'US', cola_pct: null, set_by: 'Finance / Admin' }, { region: 'LatAm', cola_pct: null, set_by: 'Finance / Admin' }]).map(
            (r) => (
              <tr key={r.region || 'row'}>
                <td>{esc(r.region || '—')}</td>
                <td>
                  {data!.cola_can_edit ? (
                    <input
                      className="in"
                      type="number"
                      min={0}
                      max={100}
                      step={0.1}
                      value={colaDraft[r.region ?? ''] ?? ''}
                      onChange={(e) => setColaDraft((prev) => ({ ...prev, [r.region ?? '']: e.target.value }))}
                    />
                  ) : (
                    r.cola_pct != null && Number.isFinite(Number(r.cola_pct))
                      ? displayPctWhole(Number(r.cola_pct), 'live')
                      : '—'
                  )}
                </td>
                <td>{esc(r.set_by)}</td>
              </tr>
            ),
          )}
        </tbody>
      </table>
      {!data!.cola_can_edit && data!.cola_table === 'cola_rule' ? (
        <div className="note e" style={{ marginTop: 8 }}>
          Regional COLA master is present but schema verification failed — see SSMS inspection script.
        </div>
      ) : null}
      {data!.cola_can_edit ? (
        <div style={{ marginTop: 10, display: 'flex', gap: 8 }}>
          <button
            type="button"
            className="btn p"
            disabled={saving}
            onClick={async () => {
              setSaving(true);
              setError('');
              try {
                const rules = Object.entries(colaDraft)
                  .filter(([, v]) => v.trim() !== '')
                  .map(([region, v]) => ({
                    region,
                    cola_pct: Number(v),
                    expected_cola_rule_id: colaRuleIds[region] ?? null,
                  }));
                await saveColaRules(rules);
                await load(side);
                onColaSaved?.();
              } catch (e) {
                setError(e instanceof Error ? e.message : 'COLA save failed');
              } finally {
                setSaving(false);
              }
            }}
          >
            Save COLA
          </button>
        </div>
      ) : null}
      {error && data ? <div className="note e" style={{ marginTop: 8 }}>{esc(error)}</div> : null}
    </>
  );
}

export function LiveVerticalGmEditor({ onSaved }: { onSaved?: () => void }) {
  const [data, setData] = useState<VerticalGmMasterPayload | null>(null);
  const [draft, setDraft] = useState<Record<string, { on: string; off: string; all: string }>>({});
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setError('');
    const payload = await fetchVerticalGmMaster();
    setData(payload);
    const next: Record<string, { on: string; off: string; all: string }> = {};
    payload.rows.forEach((r) => {
      next[r.project_vertical] = {
        on: r.onshore_gm_ratio != null ? String(r.onshore_gm_ratio) : '',
        off: r.offshore_gm_ratio != null ? String(r.offshore_gm_ratio) : '',
        all: r.overall_gm_ratio != null ? String(r.overall_gm_ratio) : '',
      };
    });
    setDraft(next);
  }, []);

  useEffect(() => {
    void load().catch((e) => setError(e instanceof Error ? e.message : 'Load failed'));
  }, [load]);

  if (!data && !error) return <p className="mut">Loading…</p>;
  if (error && !data) return <div className="note e">{esc(error)}</div>;

  return (
    <>
      {data!.derivation_note ? (
        <div className="note i" style={{ marginBottom: 8 }}>
          {esc(data!.derivation_note)}
        </div>
      ) : null}
      <table>
        <thead>
          <tr>
            <th>Project Vertical</th>
            <th>Onshore GM ratio</th>
            <th>Offshore GM ratio</th>
            <th>Overall GM ratio</th>
          </tr>
        </thead>
        <tbody>
          {data!.rows.map((r) => (
            <tr key={r.project_vertical}>
              <td>{esc(r.project_vertical)}</td>
              {(['on', 'off', 'all'] as const).map((key) => (
                <td key={key}>
                  {data!.can_edit ? (
                    <input
                      className="in"
                      type="number"
                      min={0}
                      max={1}
                      step={0.01}
                      value={draft[r.project_vertical]?.[key] ?? ''}
                      onChange={(e) =>
                        setDraft((prev) => ({
                          ...prev,
                          [r.project_vertical]: {
                            ...prev[r.project_vertical],
                            [key]: e.target.value,
                          },
                        }))
                      }
                    />
                  ) : (
                    (() => {
                      const raw =
                        key === 'on' ? r.onshore_gm_ratio : key === 'off' ? r.offshore_gm_ratio : r.overall_gm_ratio;
                      return raw != null && Number.isFinite(Number(raw))
                        ? displayGmRatio(Number(raw), 'live')
                        : '—';
                    })()
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {data!.can_edit ? (
        <SaveRateButtons
          saving={saving}
          onSave={async () => {
            setSaving(true);
            setError('');
            try {
              const rows = data!.rows.map((r) => {
                const d = draft[r.project_vertical];
                return {
                  project_vertical: r.project_vertical,
                  onshore_gm_ratio: Number(d.on),
                  offshore_gm_ratio: Number(d.off),
                  overall_gm_ratio: Number(d.all),
                };
              });
              await saveVerticalGmMaster(rows);
              await load();
              onSaved?.();
            } catch (e) {
              setError(e instanceof Error ? e.message : 'Save failed');
            } finally {
              setSaving(false);
            }
          }}
          onCancel={() => void load()}
        />
      ) : null}
      {error && data ? <div className="note e" style={{ marginTop: 8 }}>{esc(error)}</div> : null}
    </>
  );
}

function SaveRateButtons({
  onSave,
  onCancel,
  saving,
}: {
  onSave: () => void;
  onCancel: () => void;
  saving: boolean;
}) {
  return (
    <div style={{ marginTop: 10, display: 'flex', gap: 8 }}>
      <button type="button" className="btn p" disabled={saving} onClick={() => void onSave()}>
        Save rates
      </button>
      <button type="button" className="btn" disabled={saving} onClick={onCancel}>
        Cancel
      </button>
    </div>
  );
}
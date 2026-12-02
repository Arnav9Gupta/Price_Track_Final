import { CATS, COLS, EXPS } from '../../domain/constants';
import {
  LIVE_RESOURCE_CATEGORIES,
  LIVE_RESOURCE_COLUMN_LABELS,
  LIVE_RESOURCE_EXPERIENCE,
  LIVE_RESOURCE_PLACEHOLDERS,
  LIVE_RESOURCE_ROLES,
  isLiveCategory,
  isLiveExperience,
  isLiveRole,
  normalizeLiveExperience,
} from '../../live/liveResourceOptions';
import { calcRow, totals } from '../../domain/calc';
import { esc, money, rt } from '../../domain/format';
import { displayMoney, displayRate } from '../../live/liveDisplay';
import { livePctDisplay } from '../../live/liveFormatNumbers';
import { costOk } from '../../domain/permissions';
import type { AppDataMode } from '../../context/AppDataContext';
import type { DemoUser, AppDatabase, ResourceRow, WorkCopy } from '../../domain/types';

type Side = 'Onshore' | 'Offshore';

function cellValue(
  side: Side,
  r: ResourceRow,
  key: string,
  user: DemoUser,
  db: AppDatabase,
  mode: AppDataMode,
) {
  const col = COLS[side].find((x) => x[0] === key);
  const x = calcRow(side, r, db);
  if (col && col[2] && !costOk(user, db, mode)) return <span className="rs">Restricted</span>;
  if (key === 'unused') {
    const bill = Number(r.bill);
    if (!Number.isFinite(bill)) return '—';
    const unused = 100 - bill;
    return mode === 'live' ? livePctDisplay(unused) : unused.toLocaleString('en-US', { maximumFractionDigits: 2 }) + '%';
  }
  if (['c1', 'ctc', 'rph'].includes(key)) {
    if (x.err === 'select') return '—';
    if (!x.m) return <span className="miss">Rate missing</span>;
    const v = x.m.v?.[key as keyof typeof x.m.v];
    if (key === 'ctc') {
      if (v == null || (typeof v === 'number' && Number.isNaN(v))) {
        return <span className="miss">Reference missing</span>;
      }
      return displayMoney(v, mode);
    }
    if (v == null) return '—';
    return displayRate(v, mode);
  }
  if (key === 'tc') {
    if (x.cost == null) return <span className="miss">Incomplete</span>;
    return displayMoney(x.cost, mode);
  }
  if (x.rev == null) return <span className="miss">Incomplete</span>;
  return displayMoney(x.rev, mode);
}

export function ResourceTable({
  side,
  rows,
  work,
  editable,
  user,
  db,
  onChange,
  onAdd,
  onDup,
  onDel,
  demoRateEd,
  liveRoleText,
  liveEstimationDropdowns,
  resourceLoadError,
  onRetryLoad,
  mode = 'preview',
}: {
  side: Side;
  rows: ResourceRow[];
  work: WorkCopy;
  editable: boolean;
  demoRateEd?: boolean;
  user: DemoUser;
  db: AppDatabase;
  mode?: AppDataMode;
  onChange: (side: Side, index: number, field: string, value: string) => void;
  onAdd: () => void;
  onDup: (index: number) => void;
  onDel: (index: number) => void;
  liveRoleText?: boolean;
  /** Live Mode: fixed estimation dropdown contract (Preview unchanged). */
  liveEstimationDropdowns?: boolean;
  resourceLoadError?: string | null;
  onRetryLoad?: () => void;
}) {
  const t = totals(work.on, work.off, work.bench, work.odc, work.legacyODC, work.legacyAdditionalCost, db)[
    side === 'Onshore' ? 'on' : 'off'
  ];
  const cats = liveEstimationDropdowns ? [...LIVE_RESOURCE_CATEGORIES] : Object.keys(CATS);
  const exps = liveEstimationDropdowns ? [...LIVE_RESOURCE_EXPERIENCE] : [...EXPS];
  const rolesForRow = (row: ResourceRow) => (liveEstimationDropdowns ? [...LIVE_RESOURCE_ROLES] : CATS[row.cat] || []);
  const liveCatSelectValue = (row: ResourceRow) => {
    const v = row.cat.trim();
    return liveEstimationDropdowns && v && isLiveCategory(v) ? v : liveEstimationDropdowns ? '' : row.cat;
  };
  const liveRoleSelectValue = (row: ResourceRow) => {
    const v = (row.role || row.roleLabel || '').trim();
    return liveEstimationDropdowns && v && isLiveRole(v) ? v : liveEstimationDropdowns ? '' : row.role;
  };
  const liveExpSelectValue = (row: ResourceRow) => {
    const v = normalizeLiveExperience(row.exp);
    return liveEstimationDropdowns && v && isLiveExperience(v) ? v : liveEstimationDropdowns ? '' : row.exp;
  };
  const colLabel = (key: string, defaultLabel: string) =>
    liveEstimationDropdowns ? LIVE_RESOURCE_COLUMN_LABELS[key] ?? defaultLabel : defaultLabel;

  return (
    <>
      <div className="cardh" style={{ borderTop: '1px solid var(--bd)' }}>
        <b>{side}</b>
        <span>
          {editable ? (
            <button type="button" className="btn sm" onClick={onAdd}>
              + Add resource row
            </button>
          ) : (
            <span className="mut">Read-only</span>
          )}
        </span>
      </div>
      <div className="tw" style={{ maxHeight: 460, border: 0, borderRadius: 0 }}>
        <table>
          <thead>
            <tr>
              <th className="f1">#</th>
              <th className="f2">Manage</th>
              {COLS[side].map((c, i) => (
                <th key={c[0]} className={i <= 2 ? `f${i + 1}` : ''}>
                  {colLabel(c[0], c[1])}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {!rows.length ? (
              <tr>
                <td colSpan={COLS[side].length + 2} className="mut" style={{ padding: 14 }}>
                  {resourceLoadError ? (
                    <>
                      <span className="e">Failed to load {side} resources: {resourceLoadError}</span>
                      {onRetryLoad ? (
                        <>
                          {' '}
                          <button type="button" className="btn sm" onClick={onRetryLoad}>
                            Retry
                          </button>
                        </>
                      ) : null}
                    </>
                  ) : (
                    <>
                      No resource rows loaded for {side}. In Live Mode, open the case and confirm{' '}
                      <code>/draft/resources?delivery_side={side}</code> returns data.
                    </>
                  )}
                </td>
              </tr>
            ) : null}
            {rows.map((r, i) => (
              <tr key={r.id} id={`r-${side}-${i}`}>
                <td className="f1 mut">{i + 1}</td>
                <td className="f2">
                  {editable && (
                    <>
                      <button type="button" className="btn sm" onClick={() => onDup(i)} title="Duplicate">
                        ⧉
                      </button>{' '}
                      <button type="button" className="btn sm d" onClick={() => onDel(i)} title="Remove">
                        ✕
                      </button>
                    </>
                  )}
                </td>
                <td className="f3">
                  {editable ? (
                    <select className="ed" value={liveCatSelectValue(r)} onChange={(e) => onChange(side, i, 'cat', e.target.value)}>
                      <option value="">
                        {liveEstimationDropdowns ? LIVE_RESOURCE_PLACEHOLDERS.cat : 'Select category'}
                      </option>
                      {cats.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))}
                    </select>
                  ) : (
                    esc(r.cat || '—')
                  )}
                </td>
                <td>
                  {editable ? (
                    liveRoleText && !liveEstimationDropdowns ? (
                      <input
                        className="ed"
                        type="text"
                        maxLength={128}
                        value={r.role || r.roleLabel || ''}
                        onChange={(e) => onChange(side, i, 'role', e.target.value)}
                        placeholder="Role reference"
                      />
                    ) : (
                      <select
                        className="ed"
                        value={liveRoleSelectValue(r)}
                        onChange={(e) => onChange(side, i, 'role', e.target.value)}
                      >
                        <option value="">
                          {liveEstimationDropdowns ? LIVE_RESOURCE_PLACEHOLDERS.role : 'Select role'}
                        </option>
                        {rolesForRow(r).map((role) => (
                          <option key={role} value={role}>
                            {role}
                          </option>
                        ))}
                      </select>
                    )
                  ) : (
                    esc(r.role || r.roleLabel || '—')
                  )}
                </td>
                <td>
                  {editable ? (
                    <select
                      className="ed"
                      value={liveExpSelectValue(r)}
                      onChange={(e) => onChange(side, i, 'exp', e.target.value)}
                    >
                      <option value="">
                        {liveEstimationDropdowns ? LIVE_RESOURCE_PLACEHOLDERS.exp : 'Select experience'}
                      </option>
                      {exps.map((e) => (
                        <option key={e} value={e}>
                          {e}
                        </option>
                      ))}
                    </select>
                  ) : (
                    esc(r.exp || '—')
                  )}
                </td>
                <td className="r">
                  {editable ? (
                    <input
                      className="ed n"
                      type="number"
                      min={0}
                      step={1}
                      value={r.ppl}
                      onChange={(e) => onChange(side, i, 'ppl', e.target.value)}
                    />
                  ) : (
                    esc(r.ppl)
                  )}
                </td>
                <td className="r">
                  {editable ? (
                    <input
                      className="ed n"
                      type="number"
                      min={0}
                      value={r.mo}
                      onChange={(e) => onChange(side, i, 'mo', e.target.value)}
                    />
                  ) : (
                    esc(r.mo)
                  )}
                </td>
                <td className="r">
                  {editable ? (
                    <input
                      className="ed n"
                      type="number"
                      min={0}
                      max={100}
                      value={r.bill}
                      onChange={(e) => onChange(side, i, 'bill', e.target.value)}
                    />
                  ) : (
                    esc(r.bill)
                  )}
                </td>
                <td className="r ro">{cellValue(side, r, 'unused', user, db, mode)}</td>
                <td className="r">
                  {editable ? (
                    <select
                      className="ed unused-select"
                      disabled={Number(r.bill) === 100}
                      value={Number(r.bill) === 100 ? '' : r.covered || ''}
                      onChange={(e) => onChange(side, i, 'covered', e.target.value)}
                    >
                      <option value="">{Number(r.bill) === 100 ? 'Not Applicable' : liveEstimationDropdowns ? LIVE_RESOURCE_PLACEHOLDERS.covered : 'Select'}</option>
                      <option value="Yes">Yes</option>
                      <option value="No">No</option>
                    </select>
                  ) : Number(r.bill) === 100 ? (
                    'Not Applicable'
                  ) : (
                    esc(r.covered || 'Unconfirmed')
                  )}
                </td>
                {['c1', 'ctc', 'rph', 'tc', 'tr'].map((k) => (
                  <td key={k} className="r ro">
                    {demoRateEd && ['c1', 'rph'].includes(k) && editable ? (
                      <input
                        className="ed n"
                        type="number"
                        min={0}
                        step={0.01}
                        data-demo-rate={`${side}|${i}|${k}`}
                        value={r.demoRateInputs?.[(side === 'Onshore') === (k === 'c1') ? 'cost' : 'price'] ?? calcRow(side, r).m?.[(side === 'Onshore') === (k === 'c1') ? 'cost' : 'price'] ?? ''}
                        onChange={(e) => {
                          const kind = (side === 'Onshore') === (k === 'c1') ? 'cost' : 'price';
                          onChange(side, i, `demoRate:${kind}`, e.target.value);
                        }}
                      />
                    ) : (
                      cellValue(side, r, k, user, db, mode)
                    )}
                  </td>
                ))}
                <td>
                  {editable ? (
                    <input className="ed t" value={r.notes || ''} onChange={(e) => onChange(side, i, 'notes', e.target.value)} />
                  ) : (
                    esc(r.notes) || '—'
                  )}
                </td>
              </tr>
            ))}
            {!rows.length && (
              <tr>
                <td colSpan={16} className="mut" style={{ padding: 12 }}>
                  No {side.toLowerCase()} rows yet.
                </td>
              </tr>
            )}
            <tr className="tot">
              <td className="f1" />
              <td className="f2" />
              <td className="f3">
                Total
              </td>
              <td colSpan={2} className="mut">
                —
              </td>
              <td className="r">{t.people}</td>
              <td colSpan={3} className="mut" />
              <td colSpan={5} className="mut" />
              <td className="r">
                {costOk(user, db, mode) ? (t.cost == null ? <span className="miss">Unavailable</span> : displayMoney(t.cost, mode)) : <span className="rs">Restricted</span>}
              </td>
              <td className="r">{t.rev == null ? <span className="miss">Unavailable</span> : displayMoney(t.rev, mode)}</td>
              <td />
            </tr>
          </tbody>
        </table>
      </div>
    </>
  );
}
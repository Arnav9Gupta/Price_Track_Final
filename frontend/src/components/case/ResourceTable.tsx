import { useState } from 'react';
import { CATS, COLS, EXPS } from '../../domain/constants';
import {
  LIVE_RESOURCE_CATEGORIES,
  LIVE_RESOURCE_COLUMN_LABELS,
  LIVE_RESOURCE_EXPERIENCE,
  LIVE_RESOURCE_PLACEHOLDERS,
  isLiveCategory,
  isLiveExperience,
  isLiveRole,
  liveRolesForCategory,
  normalizeLiveExperience,
} from '../../live/liveResourceOptions';
import { calcRow, totals, type CalcOptions } from '../../domain/calc';
import {
  deriveUtilizationMetrics,
  formatUtilizationHours,
  formatUtilizationPercentDisplay,
  resolveHoursPerMonth,
} from '../../domain/resourceUtilization';
import { parseCapturedHoursPerMonth } from '../../live/liveWorkingHours';
import { SearchableSelect } from '../common/SearchableSelect';
import { esc } from '../../domain/format';
import { displayMoney, displayRate, displayCount } from '../../live/liveDisplay';
import { livePctDisplay } from '../../live/liveFormatNumbers';
import {
  annualCtcFromEffective,
  columnRateKind,
  effectiveCostPrice,
  isRateInputColumn,
} from '../../live/resourceTableColumns';
import { rateInputDisplayValue } from '../../live/liveRateInput';
import { costOk } from '../../domain/permissions';
import type { AppDataMode } from '../../context/AppDataContext';
import type { DemoUser, AppDatabase, ResourceRow, WorkCopy } from '../../domain/types';

type Side = 'Onshore' | 'Offshore';

function liveInputNum(mode: AppDataMode, raw: string | number, focused = false): string {
  const s = String(raw ?? '');
  if (mode !== 'live' || focused || s === '') return s;
  const n = Number(s);
  return Number.isFinite(n) ? String(Math.round(n)) : s;
}

function financialCell(
  side: Side,
  r: ResourceRow,
  key: string,
  user: DemoUser,
  db: AppDatabase,
  mode: AppDataMode,
  calcOptions: CalcOptions,
) {
  const col = COLS[side].find((x) => x[0] === key);
  const x = calcRow(side, r, db, mode, calcOptions);
  if (col && col[2] && !costOk(user, db, mode)) return <span className="rs">Restricted</span>;

  if (key === 'unused' || key === 'hoursUsed' || key === 'unusedHrs') {
    const metrics = deriveUtilizationMetrics(r, resolveHoursPerMonth(calcOptions.hoursPerMonth));
    if (key === 'hoursUsed') {
      const v = metrics.hoursUsed;
      return v == null ? '—' : formatUtilizationHours(v, mode, false);
    }
    if (key === 'unusedHrs') {
      const v = metrics.unusedHours;
      return v == null ? '—' : formatUtilizationHours(v, mode, false);
    }
    const unused = metrics.unusedPct;
    if (unused == null) return '—';
    return mode === 'live' ? livePctDisplay(unused) : unused.toLocaleString('en-US', { maximumFractionDigits: 2 }) + '%';
  }

  const kind = columnRateKind(side, key);
  if (kind === 'cost' || kind === 'price') {
    if (x.err === 'select') return '—';
    const { cost, price } = effectiveCostPrice(x);
    const val = kind === 'cost' ? cost : price;
    if (kind === 'cost' && mode === 'live') {
      if (r.masterCostLookupState === 'loading') {
        return <span className="mut">Resolving…</span>;
      }
      if (r.masterCostLookupState === 'error') {
        return (
          <span className="miss" title={r.masterCostLookupError || 'Pricing Master lookup failed'}>
            Lookup failed
          </span>
        );
      }
      if (val == null || !Number.isFinite(val)) {
        return (
          <span className="miss" title={r.masterCostLookupError || undefined}>
            {r.masterCostLookupState === 'missing' ? 'Missing master cost' : 'Missing master cost'}
          </span>
        );
      }
      return (
        <span className="ro db-cost-rate" title="Cost ($/hr) is controlled by Pricing Master">
          {displayRate(val, mode)}
        </span>
      );
    }
    if (val == null || !Number.isFinite(val)) {
      if (kind === 'cost' && db.costMasterConfigured) {
        return <span className="miss">Missing master cost</span>;
      }
      return <span className="miss">Enter rate</span>;
    }
    if (kind === 'cost' && db.costMasterConfigured) {
      return (
        <span className="ro db-cost-rate" title="Cost ($/hr) is controlled by Pricing Master">
          {displayRate(val, mode)}
        </span>
      );
    }
    return displayRate(val, mode);
  }

  if (kind === 'ctc') {
    if (x.err === 'select') return '—';
    const { cost } = effectiveCostPrice(x);
    const ctc = annualCtcFromEffective(cost);
    if (ctc == null) return <span className="miss">Enter cost $/hr</span>;
    return displayMoney(ctc, mode);
  }

  if (key === 'tc') {
    if (x.cost == null) {
      const { cost } = effectiveCostPrice(x);
      if (cost == null) return <span className="miss">Enter cost $/hr</span>;
      return <span className="miss">Complete effort inputs</span>;
    }
    return displayMoney(x.cost, mode);
  }

  if (key === 'tr') {
    if (x.rev == null) {
      const { price } = effectiveCostPrice(x);
      if (price == null) return <span className="miss">Enter price $/hr</span>;
      return <span className="miss">Complete effort inputs</span>;
    }
    return displayMoney(x.rev, mode);
  }

  return '—';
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
  hoursPerMonth,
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
  liveEstimationDropdowns?: boolean;
  resourceLoadError?: string | null;
  onRetryLoad?: () => void;
  hoursPerMonth?: number | string | null;
}) {
  const [focusedField, setFocusedField] = useState<string | null>(null);
  const inputKey = (rowIndex: number, colKey: string) => `${side}|${rowIndex}|${colKey}`;
  const resolvedHpm: number | null =
    hoursPerMonth === undefined ? resolveHoursPerMonth(undefined) : parseCapturedHoursPerMonth(hoursPerMonth);
  const calcOptions: CalcOptions = { hoursPerMonth: resolvedHpm };
  const t = totals(
    work.on,
    work.off,
    work.bench,
    work.odc,
    work.legacyODC,
    work.legacyAdditionalCost,
    db,
    calcOptions,
  )[
    side === 'Onshore' ? 'on' : 'off'
  ];
  const cols = COLS[side];
  const cats = liveEstimationDropdowns ? [...LIVE_RESOURCE_CATEGORIES] : Object.keys(CATS);
  const exps = liveEstimationDropdowns ? [...LIVE_RESOURCE_EXPERIENCE] : [...EXPS];
  const rolesForRow = (row: ResourceRow) =>
    liveRolesForCategory(row.cat, !!liveEstimationDropdowns);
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

  const renderCol = (r: ResourceRow, i: number, colKey: string, label: string) => {
    const financial = ['c1', 'ctc', 'rph', 'tc', 'tr'].includes(colKey);
    const utilNumeric = ['ppl', 'mo', 'bill', 'hoursUsed', 'unused', 'unusedHrs'].includes(colKey);
    const className = financial ? 'r ro' : utilNumeric ? 'r' : '';
    const metrics = deriveUtilizationMetrics(r, resolvedHpm);

    switch (colKey) {
      case 'cat':
        return (
          <td className="f3">
            {editable ? (
              liveEstimationDropdowns ? (
                <SearchableSelect
                  className="ed"
                  value={liveCatSelectValue(r)}
                  options={cats}
                  placeholder={LIVE_RESOURCE_PLACEHOLDERS.cat}
                  ariaLabel={colLabel('cat', label)}
                  onCommit={(v) => onChange(side, i, 'cat', v)}
                />
              ) : (
                <select className="ed" value={liveCatSelectValue(r)} onChange={(e) => onChange(side, i, 'cat', e.target.value)}>
                  <option value="">Select category</option>
                  {cats.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              )
            ) : (
              esc(r.cat || '—')
            )}
          </td>
        );
      case 'role':
        return (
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
              ) : liveEstimationDropdowns ? (
                <SearchableSelect
                  className="ed"
                  value={liveRoleSelectValue(r)}
                  options={rolesForRow(r)}
                  placeholder={LIVE_RESOURCE_PLACEHOLDERS.role}
                  ariaLabel={colLabel('role', label)}
                  onCommit={(v) => onChange(side, i, 'role', v)}
                />
              ) : (
                <select className="ed" value={liveRoleSelectValue(r)} onChange={(e) => onChange(side, i, 'role', e.target.value)}>
                  <option value="">Select role</option>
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
        );
      case 'exp':
        return (
          <td>
            {editable ? (
              liveEstimationDropdowns ? (
                <SearchableSelect
                  className="ed"
                  value={liveExpSelectValue(r)}
                  options={exps}
                  placeholder={LIVE_RESOURCE_PLACEHOLDERS.exp}
                  ariaLabel={colLabel('exp', label)}
                  onCommit={(v) => onChange(side, i, 'exp', v)}
                />
              ) : (
                <select className="ed" value={liveExpSelectValue(r)} onChange={(e) => onChange(side, i, 'exp', e.target.value)}>
                  <option value="">Select experience</option>
                  {exps.map((e) => (
                    <option key={e} value={e}>
                      {e}
                    </option>
                  ))}
                </select>
              )
            ) : (
              esc(r.exp || '—')
            )}
          </td>
        );
      case 'ppl':
        return (
          <td className={className}>
            {editable ? (
              <input
                className="ed n"
                type="number"
                min={0}
                step={1}
                value={liveInputNum(mode, r.ppl, focusedField === inputKey(i, 'ppl'))}
                onFocus={() => setFocusedField(inputKey(i, 'ppl'))}
                onBlur={() => setFocusedField((cur) => (cur === inputKey(i, 'ppl') ? null : cur))}
                onChange={(e) => onChange(side, i, 'ppl', e.target.value)}
              />
            ) : (
              mode === 'live' ? displayCount(r.ppl, mode) : esc(r.ppl)
            )}
          </td>
        );
      case 'mo':
        return (
          <td className={className}>
            {editable ? (
              <input
                className="ed n"
                type="number"
                min={0}
                step={1}
                value={liveInputNum(mode, r.mo, focusedField === inputKey(i, 'mo'))}
                onFocus={() => setFocusedField(inputKey(i, 'mo'))}
                onBlur={() => setFocusedField((cur) => (cur === inputKey(i, 'mo') ? null : cur))}
                onChange={(e) => onChange(side, i, 'mo', e.target.value)}
              />
            ) : (
              mode === 'live' ? displayCount(r.mo, mode) : esc(r.mo)
            )}
          </td>
        );
      case 'bill':
        return (
          <td className={className}>
            {editable ? (
              <input
                className="ed n"
                type="number"
                min={0}
                max={100}
                step="any"
                value={formatUtilizationPercentDisplay(
                  metrics.utilizationPct,
                  mode,
                  focusedField === inputKey(i, 'bill'),
                  String(r.bill ?? ''),
                )}
                onFocus={() => setFocusedField(inputKey(i, 'bill'))}
                onBlur={() => setFocusedField((cur) => (cur === inputKey(i, 'bill') ? null : cur))}
                onChange={(e) => onChange(side, i, 'bill', e.target.value)}
              />
            ) : metrics.utilizationPct == null ? (
              '—'
            ) : mode === 'live' ? (
              livePctDisplay(metrics.utilizationPct)
            ) : (
              esc(r.bill)
            )}
          </td>
        );
      case 'hoursUsed':
        return (
          <td className={className}>
            {editable ? (
              <input
                className="ed n"
                type="number"
                min={0}
                step="any"
                value={formatUtilizationHours(
                  metrics.hoursUsed,
                  mode,
                  focusedField === inputKey(i, 'hoursUsed'),
                  focusedField === inputKey(i, 'hoursUsed') ? String(metrics.hoursUsed ?? '') : undefined,
                )}
                onFocus={() => setFocusedField(inputKey(i, 'hoursUsed'))}
                onBlur={() => setFocusedField((cur) => (cur === inputKey(i, 'hoursUsed') ? null : cur))}
                onChange={(e) => onChange(side, i, 'hoursUsed', e.target.value)}
              />
            ) : (
              financialCell(side, r, 'hoursUsed', user, db, mode, calcOptions)
            )}
          </td>
        );
      case 'covered':
        return (
          <td className={className}>
            {editable ? (
              <select
                className="ed unused-select"
                disabled={Number(r.bill) === 100}
                value={Number(r.bill) === 100 ? '' : r.covered || ''}
                onChange={(e) => onChange(side, i, 'covered', e.target.value)}
              >
                <option value="">
                  {Number(r.bill) === 100 ? 'Not Applicable' : liveEstimationDropdowns ? LIVE_RESOURCE_PLACEHOLDERS.covered : 'Select'}
                </option>
                <option value="Yes">Yes</option>
                <option value="No">No</option>
              </select>
            ) : Number(r.bill) === 100 ? (
              'Not Applicable'
            ) : (
              esc(r.covered || 'Unconfirmed')
            )}
          </td>
        );
      case 'unused':
        return (
          <td className={className}>
            {editable ? (
              <input
                className="ed n"
                type="number"
                min={0}
                max={100}
                step="any"
                value={formatUtilizationPercentDisplay(
                  metrics.unusedPct,
                  mode,
                  focusedField === inputKey(i, 'unused'),
                  focusedField === inputKey(i, 'unused') ? String(metrics.unusedPct ?? '') : undefined,
                )}
                onFocus={() => setFocusedField(inputKey(i, 'unused'))}
                onBlur={() => setFocusedField((cur) => (cur === inputKey(i, 'unused') ? null : cur))}
                onChange={(e) => onChange(side, i, 'unused', e.target.value)}
              />
            ) : (
              financialCell(side, r, 'unused', user, db, mode, calcOptions)
            )}
          </td>
        );
      case 'unusedHrs':
        return (
          <td className={className}>
            {editable ? (
              <input
                className="ed n"
                type="number"
                min={0}
                step="any"
                value={formatUtilizationHours(
                  metrics.unusedHours,
                  mode,
                  focusedField === inputKey(i, 'unusedHrs'),
                  undefined,
                )}
                onFocus={() => setFocusedField(inputKey(i, 'unusedHrs'))}
                onBlur={() => setFocusedField((cur) => (cur === inputKey(i, 'unusedHrs') ? null : cur))}
                onChange={(e) => onChange(side, i, 'unusedHrs', e.target.value)}
              />
            ) : (
              financialCell(side, r, 'unusedHrs', user, db, mode, calcOptions)
            )}
          </td>
        );
      case 'notes':
        return (
          <td>
            {editable ? (
              <input className="ed t" value={r.notes || ''} onChange={(e) => onChange(side, i, 'notes', e.target.value)} />
            ) : (
              esc(r.notes) || '—'
            )}
          </td>
        );
      default:
        return (
          <td key={colKey} className={className}>
            {(() => {
              const kind = columnRateKind(side, colKey);
              const costLocked = kind === 'cost' && (mode === 'live' || db.costMasterConfigured);
              const priceEditable = demoRateEd && isRateInputColumn(side, colKey) && kind === 'price';
              if (costLocked || !priceEditable) {
                return financialCell(side, r, colKey, user, db, mode, calcOptions);
              }
              return (
              <input
                className="ed n"
                type={mode === 'live' ? 'text' : 'number'}
                inputMode={mode === 'live' ? 'decimal' : undefined}
                min={mode === 'live' ? undefined : 0}
                step={mode === 'live' ? undefined : 'any'}
                data-demo-rate={`${side}|${i}|${colKey}`}
                value={(() => {
                  const raw = rateInputDisplayValue(side, r, colKey, db);
                  const focused = focusedField === inputKey(i, colKey);
                  return mode === 'live' && !focused ? liveInputNum(mode, raw, false) : raw;
                })()}
                onFocus={() => setFocusedField(inputKey(i, colKey))}
                onBlur={() => setFocusedField((cur) => (cur === inputKey(i, colKey) ? null : cur))}
                onChange={(e) => onChange(side, i, `demoRate:price`, e.target.value)}
              />
              );
            })()}
          </td>
        );
    }
  };

  const footerContent = (colKey: string) => {
    switch (colKey) {
      case 'cat':
        return 'Total';
      case 'ppl':
        return mode === 'live' ? displayCount(t.people, mode) : t.people;
      case 'tc':
        return costOk(user, db, mode) ? (t.cost == null ? <span className="miss">Unavailable</span> : displayMoney(t.cost, mode)) : <span className="rs">Restricted</span>;
      case 'tr':
        return t.rev == null ? <span className="miss">Unavailable</span> : displayMoney(t.rev, mode);
      default:
        return '—';
    }
  };

  const footerClass = (colKey: string) => {
    if (colKey === 'cat') return 'f3';
    if (['ppl', 'tc', 'tr'].includes(colKey)) return 'r';
    return 'mut';
  };

  const colspan = 2 + cols.length;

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
              {cols.map((c, i) => (
                <th key={c[0]} className={i <= 2 ? `f${i + 1}` : ''}>
                  {colLabel(c[0], c[1])}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {!rows.length ? (
              <tr>
                <td colSpan={colspan} className="mut" style={{ padding: 14 }}>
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
                {cols.map((c) => renderCol(r, i, c[0], c[1]))}
              </tr>
            ))}
            {rows.length > 0 && (
              <tr className="tot">
                <td className="f1" />
                <td className="f2" />
                {cols.map((c) => (
                  <td key={`tot-${c[0]}`} className={footerClass(c[0])}>
                    {footerContent(c[0])}
                  </td>
                ))}
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
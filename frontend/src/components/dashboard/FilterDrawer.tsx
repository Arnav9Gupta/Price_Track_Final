import { STAT, TYPES, USERS } from '../../domain/constants';
import { esc } from '../../domain/format';
import { usePreview } from '../../preview/PreviewContext';
import type { PricingCase } from '../../domain/types';

const FILTER_KEYS = [
  ['status', 'Status', (c: PricingCase) => c.status],
  ['acc', 'Account', (c: PricingCase) => c.acc],
  ['bu', 'BU', (c: PricingCase) => c.bu],
  ['cap', 'Capability', (c: PricingCase) => c.cap],
  ['model', 'Model', (c: PricingCase) => c.model],
  ['asg', 'Tech COE estimator', (c: PricingCase) => c.est],
] as const;

/** Sidebar filter panel (`aside.fp`); parent supplies `details.pt-filter-drawer` when open. */
export function FilterDrawer() {
  const { db, ui, setUi } = usePreview();
  const all = db.cases;
  const pick = (vals: string[]) => [...new Set(vals.filter(Boolean))].sort();

  return (
    <aside className="fp" aria-label="Filters">
      <div className="pt-filters-heading">
        <b>Filters</b>
        <button type="button" className="btn sm" data-a="fp" title="Collapse filters" onClick={() => setUi({ fpane: false })}>
          ‹
        </button>
        <button
          type="button"
          className="btn sm"
          onClick={() =>
            setUi({
              f: { ...ui.f, q: '', status: '', acc: '', bu: '', cap: '', model: '', asg: '', oppType: '' },
              pg: 0,
            })
          }
        >
          Clear
        </button>
      </div>
      <details className="pt-filter-accordion" open={!!ui.f.oppType || ui.filterOpen.oppType}>
        <summary>
          <span>Opportunity type</span>
          <small>{ui.f.oppType || 'Any'}</small>
        </summary>
        <select
          className="in"
          aria-label="Opportunity type"
          value={ui.f.oppType}
          onChange={(e) => setUi({ f: { ...ui.f, oppType: e.target.value, kpi: -1, status: '' }, pg: 0 })}
        >
          <option value="">All</option>
          {TYPES.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      </details>
      <div className="pt-section-label">Case attributes</div>
      {FILTER_KEYS.map(([key, lab, pickFn]) => {
        const values = key === 'status' ? STAT : pick(all.map(pickFn));
        return (
          <details key={key} className="pt-filter-accordion" open={!!ui.f[key] || ui.filterOpen[key]}>
            <summary>
              <span>{lab}</span>
              <small>{ui.f[key] || 'Any'}</small>
            </summary>
            <label className="sr-only" htmlFor={`f-${key}`}>
              {lab}
            </label>
            <select
              id={`f-${key}`}
              value={ui.f[key]}
              onChange={(e) => setUi({ f: { ...ui.f, [key]: e.target.value }, pg: 0 })}
            >
              <option value="">All</option>
              {values.map((x) => (
                <option key={x} value={x}>
                  {esc(x)}
                </option>
              ))}
            </select>
          </details>
        );
      })}
      <div className="pt-section-label">People</div>
      <details className="pt-filter-accordion">
        <summary>
          <span>Client Partner</span>
          <small>Any</small>
        </summary>
        <select className="in" disabled aria-label="Client Partner filter">
          <option>Filter placeholder — use search</option>
        </select>
      </details>
      <div className="mut" style={{ fontSize: 11, padding: '8px 4px' }}>
        Estimators: {USERS.filter((u) => u.cls === 'est').map((u) => u.name).join(', ')}
      </div>
    </aside>
  );
}
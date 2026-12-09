import { useState } from 'react';
import { esc } from '../../domain/format';
import { displayMoney } from '../../live/liveDisplay';
import { revOk } from '../../domain/permissions';
import { mapCapturedVersionState } from '../../live/liveVersionLifecycle';
import type { AppDataMode } from '../../context/AppDataContext';
import type { DemoUser, PricingCase, Version } from '../../domain/types';

type Cell = { label: string; value: React.ReactNode };

export function RoleCaseSummary({
  c,
  v,
  user,
  mode,
  variant,
  extra = [],
}: {
  c: PricingCase;
  v: Version;
  user: DemoUser;
  mode: AppDataMode;
  variant: 'approval' | 'hr';
  extra?: Cell[];
}) {
  const [collapsed, setCollapsed] = useState(false);
  const val = (x: unknown) => (x == null || x === '' ? <span className="mut">Not supplied</span> : esc(String(x)));
  const source = <span className="src">Salesforce</span>;
  const mapping = <span className="src">Mapping</span>;

  const base: Cell[] = [
    { label: 'Opportunity', value: val(c.opp) },
    { label: 'Proposal number', value: val(c.prop) },
    { label: 'Account', value: val(c.acc) },
    {
      label: 'Opportunity amount',
      value: revOk(user)
        ? c.src != null
          ? displayMoney(c.src, mode)
          : '—'
        : 'Restricted',
    },
    { label: 'Opportunity type', value: val(c.oppType) },
    { label: 'Region', value: val(c.region) },
    { label: 'Current version', value: `V${v.n} · ${esc(mapCapturedVersionState(v.state))}` },
  ];

  if (variant === 'approval') {
    base.push(
      { label: 'Case status', value: val(c.status) },
      { label: 'Tech COE estimator', value: val(c.est) },
      { label: 'BU Head', value: val(c.bur) },
    );
  }

  const cells = [...base, ...extra];

  return (
    <section className={`sec compact-summary role-opp-summary ${collapsed ? 'is-collapsed' : ''}`} id="sec-sum">
      <div className="cardh">
        <b>Case Summary</b>
        <div className="summary-heading-tools">
          <span className="mut">Read-only reference</span>
          <button
            type="button"
            className="btn sm"
            aria-expanded={!collapsed}
            onClick={() => setCollapsed((x) => !x)}
          >
            {collapsed ? 'Expand details' : 'Collapse details'}
          </button>
        </div>
      </div>
      <div className="summary-grid" id="summary-grid">
        {cells.map((cell, i) => (
          <div key={i} className="summary-cell">
            <div className="summary-field">
              <span className="lb">
                {cell.label} {'tag' in cell ? (cell as Cell & { tag?: React.ReactNode }).tag : source}
              </span>
              <span className="v">{cell.value}</span>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
import { useState, type ReactNode } from 'react';
import { esc } from '../../domain/format';
import { displayMoney } from '../../live/liveDisplay';
import { revOk } from '../../domain/permissions';
import { mapCapturedVersionState } from '../../live/liveVersionLifecycle';
import type { AppDataMode } from '../../context/AppDataContext';
import type { DemoUser, PricingCase, Version } from '../../domain/types';
import { SOURCE_BADGE_MAPPING, SOURCE_BADGE_SF } from './caseSummaryBadges';

type Cell = { label: string; value: ReactNode; tag?: ReactNode };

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

  const base: Cell[] = [
    { label: 'Opportunity', value: val(c.opp), tag: SOURCE_BADGE_SF },
    { label: 'Proposal number', value: val(c.prop), tag: SOURCE_BADGE_SF },
    { label: 'Account', value: val(c.acc), tag: SOURCE_BADGE_SF },
    {
      label: 'Opportunity amount',
      value: revOk(user)
        ? c.src != null
          ? displayMoney(c.src, mode)
          : '—'
        : 'Restricted',
      tag: SOURCE_BADGE_SF,
    },
    { label: 'Opportunity type', value: val(c.oppType), tag: SOURCE_BADGE_SF },
    { label: 'Region', value: val(c.region), tag: SOURCE_BADGE_SF },
    {
      label: 'Current version',
      value: `V${v.n} · ${esc(mapCapturedVersionState(v.state))}`,
    },
  ];

  if (variant === 'approval') {
    base.push(
      { label: 'Case status', value: val(c.status) },
      { label: 'Tech COE estimator', value: val(c.est), tag: SOURCE_BADGE_MAPPING },
      { label: 'BU Head', value: val(c.bur), tag: SOURCE_BADGE_MAPPING },
    );
  }

  const cells = [...base, ...extra];

  return (
    <section className={`sec compact-summary role-opp-summary engagement-summary ${collapsed ? 'is-collapsed' : ''}`} id="sec-sum">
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
      <div className="summary-grid engagement-overview" id="summary-grid">
        {cells.map((cell, i) => (
          <div key={i} className="summary-cell">
            <div className="summary-field">
              <span className="lb">
                {cell.label}
                {cell.tag ? <> {cell.tag}</> : null}
              </span>
              <span className="v">{cell.value}</span>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
import { esc, fT, money } from '../../domain/format';
import { latest, revOk } from '../../domain/permissions';
import { usePreview } from '../../preview/PreviewContext';
import type { PricingCase, Version } from '../../domain/types';

type Cell = { label: string; value: React.ReactNode; tag?: React.ReactNode };

export function CaseSummaryGrid({ c, v }: { c: PricingCase; v: Version }) {
  const { ui, setUi, user, toast } = usePreview();
  const val = (x: unknown) => (x == null || x === '' ? <span className="mut">Not supplied</span> : esc(String(x)));
  const source = <span className="src">Salesforce</span>;
  const mapping = <span className="src">Mapping</span>;

  const cells: Cell[] = [
    { label: 'Opportunity', value: val(c.opp), tag: source },
    { label: 'Proposal number', value: val(c.prop), tag: source },
    { label: 'Account', value: val(c.acc), tag: source },
    {
      label: 'Opportunity amount',
      value: revOk(user) ? `${money(c.src)} ${esc(c.cur || 'USD')}` : 'Restricted',
      tag: source,
    },
    { label: 'Opportunity type', value: val(c.oppType), tag: source },
    {
      label: 'Opportunity ID',
      value: (
        <>
          {val(c.oppId)}{' '}
          <button
            type="button"
            className="copy-id"
            aria-label="Copy opportunity ID"
            onClick={() => {
              void navigator.clipboard?.writeText(c.oppId);
              toast('Copied opportunity ID (Preview)');
            }}
          >
            ⧉
          </button>
        </>
      ),
      tag: source,
    },
    { label: 'BU', value: val(c.bu), tag: mapping },
    { label: 'Primary capability', value: val(c.cap), tag: mapping },
    { label: 'Model', value: val(c.model), tag: source },
    { label: 'Salesforce stage', value: val(c.stage), tag: source },
    { label: 'Client Partner', value: val(c.cp), tag: mapping },
    { label: 'Opportunity owner', value: val((c as { opportunity_owner?: string; owner?: string }).opportunity_owner || (c as { owner?: string }).owner || c.cp), tag: source },
    {
      label: 'Tech COE estimator',
      value: (
        <>
          {val(c.est)}
          {c.est === 'Aarav Rao' ? (
            <span className="bd mu" title="Single responsible estimator; no parallel analyst estimate is created.">
              {' '}
              Tech COE
            </span>
          ) : null}
        </>
      ),
      tag: mapping,
    },
    { label: 'BU Head', value: val(c.bur), tag: mapping },
    { label: 'Region', value: val(c.region), tag: source },
    { label: 'Expected close date', value: val(c.expectedCloseDate), tag: source },
    { label: 'Contract term', value: val((c as { contractTerm?: string; contract_term?: string }).contractTerm || (c as { contract_term?: string }).contract_term), tag: source },
    { label: 'Current version', value: `V${latest(c).n} · ${esc(latest(c).state)}` },
  ];

  return (
    <section className={`sec compact-summary ${ui.summaryCollapsed ? 'is-collapsed' : ''}`} id="sec-sum">
      <div className="cardh">
        <b>Case Summary</b>
        <div className="summary-heading-tools">
          <span className="mut">Read-only reference</span>
          <button
            type="button"
            className="btn sm"
            aria-expanded={!ui.summaryCollapsed}
            aria-controls="summary-grid"
            onClick={() => setUi({ summaryCollapsed: !ui.summaryCollapsed })}
          >
            {ui.summaryCollapsed ? 'Expand details' : 'Collapse details'}
          </button>
        </div>
      </div>
      <div className="summary-grid" id="summary-grid">
        {cells.map((cell, i) => (
          <div key={i} className="summary-cell">
            <div className="summary-field">
              <span className="lb">
                {cell.label} {cell.tag}
              </span>
              <span className="v">{cell.value}</span>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
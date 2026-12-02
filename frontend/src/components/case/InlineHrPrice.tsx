import { calcRow } from '../../domain/calc';
import { esc } from '../../domain/format';
import { canEditCase, costOk } from '../../domain/permissions';
import type { DemoUser, AppDatabase, PricingCase, ResourceRow, Version } from '../../domain/types';

export function InlineHrPrice({
  c,
  v,
  r,
  side,
  user,
  db,
  editable,
  onRequest,
  onValidate,
}: {
  c: PricingCase;
  v: Version;
  r: ResourceRow;
  side: 'Onshore' | 'Offshore';
  user: DemoUser;
  db: AppDatabase;
  editable: boolean;
  onRequest: () => void;
  onValidate: (requestId: string) => void;
}) {
  const q = c.hrRequests?.find((x) => x.rowId === r.id && x.version === v.n);
  const x = calcRow(side, r, db);
  const missing = (x.cost == null && x.rev == null) || r.missingLocation || (r.source === 'HR cost' && !r.hrValidated);
  if (!q) {
    if (!missing) return null;
    return (
      <button
        type="button"
        className="bd wa row-price-badge"
        disabled={!editable || !canEditCase(c, user, v.n)}
        title={editable ? 'Notify HR SPOC 1 and HR SPOC 2' : 'Assigned Tech COE can request pricing from an editable draft'}
        onClick={onRequest}
      >
        Price required
      </button>
    );
  }
  const responses = Object.entries(q.responses || {});
  if (!responses.length) return <span className="bd mu">HR price requested</span>;
  return (
    <span className="hr-inline-responses">
      {responses.map(([name, response]) => (
        <span key={name} className="hr-inline-amount">
          {esc(name)}: {costOk(user, db) || user.name === name ? `$${Number(response.cost).toFixed(2)}/hr` : 'Received'}
        </span>
      ))}
      <small>{q.status === 'Validated' ? 'Validated' : 'Received · validation pending'}</small>
      {editable && q.status !== 'Validated' ? (
        <button type="button" className="btn sm" onClick={() => onValidate(q.id)}>
          Validate
        </button>
      ) : null}
    </span>
  );
}
import { useState } from 'react';
import { esc, rt } from '../../domain/format';
import { costOk } from '../../domain/permissions';
import type { AppDatabase, DemoUser, PricingCase, Version } from '../../domain/types';
import { submitHrLegacyResponse, submitHrPrice } from '../../preview/previewActions';

export function HrWorkflowPanel({
  c,
  v,
  user,
  db,
  persist,
  onValidateRequest,
  onValidateLegacy,
}: {
  c: PricingCase;
  v: Version;
  user: DemoUser;
  db: AppDatabase;
  persist: () => void;
  onValidateRequest: (id: string) => void;
  onValidateLegacy?: () => void;
}) {
  const [legacyRate, setLegacyRate] = useState('');
  const [legacyNote, setLegacyNote] = useState('');

  if (c.hrRequests?.length) {
    return (
      <div className="hr-workflow">
        {c.hrRequests.map((q) => {
          const mine = q.responses[user.name];
          const isHr = user.cls === 'hr';
          return (
            <div key={q.id} className="hr-price-card">
              <h4>
                {esc(q.role)} · {esc(q.experience)} · {esc(q.location)}{' '}
                <span className="bd mu">
                  {q.status} · V{q.version}
                </span>
              </h4>
              {isHr ? (
                <HrPriceForm
                  requestId={q.id}
                  initialCost={mine?.cost}
                  initialPrice={mine?.price}
                  initialNote={mine?.note}
                  onSave={(cost, price, note) => submitHrPrice(db, q.id, user.name, cost, price, note, () => persist())}
                />
              ) : (
                <p>
                  {['HR SPOC 1', 'HR SPOC 2'].map((n) => `${n}: ${q.responses[n] ? 'Received' : 'Awaiting'}`).join(' · ')}
                </p>
              )}
              {user.cls === 'est' && c.est === user.name && q.status !== 'Validated' && q.version === v.n && Object.keys(q.responses).length > 0 ? (
                <button type="button" className="btn sm" onClick={() => onValidateRequest(q.id)}>
                  Validate named HR response
                </button>
              ) : null}
            </div>
          );
        })}
      </div>
    );
  }

  if (!c.hr) return null;
  const h = c.hr;
  const own = h.assigned.includes(user.name);
  const mine = h.resp[user.name];
  const both = h.assigned.every((n) => h.resp[n]);
  return (
    <div className="note i" style={{ margin: '0 0 10px' }}>
      <b>HR missing-cost request</b> — role: {esc(h.req.role)}, {h.req.exp}, {esc(h.req.skill)}, {esc(h.req.loc)}.{' '}
      <span className="mut">Responses received. Tech COE must validate a named response; no automatic average is used.</span>
      {own ? (
        mine ? (
          <div style={{ marginTop: 6 }}>
            Your response (read-only): {rt(mine.rate)}/hr — {esc(mine.assump)}
          </div>
        ) : (
          <div style={{ marginTop: 6 }}>
            <input
              className="in"
              type="number"
              min={0}
              step="any"
              placeholder="Cost $/hr"
              aria-label="Cost per hour"
              style={{ width: 110 }}
              value={legacyRate}
              onChange={(e) => setLegacyRate(e.target.value)}
            />{' '}
            <input
              className="in"
              placeholder="Assumptions (required)"
              aria-label="Assumptions"
              style={{ width: '60%' }}
              value={legacyNote}
              onChange={(e) => setLegacyNote(e.target.value)}
            />{' '}
            <button
              type="button"
              className="btn p sm"
              onClick={() => {
                submitHrLegacyResponse(db, c.id, user.name, Number(legacyRate), legacyNote, persist);
              }}
            >
              Submit my response
            </button>
            <div className="mut">Your response stays private until reconciliation. Preview Only.</div>
          </div>
        )
      ) : (
        <div style={{ marginTop: 6 }}>
          {h.assigned.map((n) => `${n}: ${h.resp[n] ? 'responded' : 'pending'}`).join(' · ')}.
          {both
            ? ' Both responses received. Tech COE must validate a named response; no automatic average is used.'
            : ' Individual responses are private until both are in.'}
          {user.cls === 'est' && user.name === c.est && both && c.hrStatus !== 'Validated' && onValidateLegacy ? (
            <p style={{ marginTop: 8 }}>
              <button type="button" className="btn sm" onClick={onValidateLegacy}>
                Validate named HR response
              </button>
            </p>
          ) : null}
        </div>
      )}
    </div>
  );
}

function HrPriceForm({
  requestId,
  initialCost,
  initialPrice,
  initialNote,
  onSave,
}: {
  requestId: string;
  initialCost?: number;
  initialPrice?: number | null;
  initialNote?: string;
  onSave: (cost: number, price: number | null, note: string) => string | null;
}) {
  const [cost, setCost] = useState(initialCost != null ? String(initialCost) : '');
  const [price, setPrice] = useState(initialPrice != null ? String(initialPrice) : '');
  const [note, setNote] = useState(initialNote || '');
  const [err, setErr] = useState<string | null>(null);
  return (
    <div className="hr-price-form">
      <label>
        Cost $/hr
        <input id={`hrcost-${requestId}`} type="number" min={0} step="any" value={cost} onChange={(e) => setCost(e.target.value)} />
      </label>
      <label>
        Selling rate $/hr
        <input id={`hrprice-${requestId}`} type="number" min={0} step="any" value={price} onChange={(e) => setPrice(e.target.value)} />
      </label>
      <label>
        Assumptions
        <input id={`hrnote-${requestId}`} value={note} onChange={(e) => setNote(e.target.value)} />
      </label>
      <button
        type="button"
        className="btn p"
        data-a="hrpriceedit"
        onClick={() => {
          const e = onSave(Number(cost), price === '' ? null : Number(price), note);
          setErr(e);
        }}
      >
        {initialCost ? 'Update' : 'Submit'} pricing
      </button>
      {err ? <p className="mut">{err}</p> : null}
      <p className="mut">You can edit your own response. Updates require Tech COE validation (Preview Only).</p>
    </div>
  );
}
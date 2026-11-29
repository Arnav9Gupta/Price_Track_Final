import { AWAIT, TYPES } from '../../domain/constants';
import { esc, fT, money } from '../../domain/format';
import { initials, typeChipClass } from '../../domain/deckHelpers';
import { canViewClientCard } from '../../domain/permissions';
import { usePreview } from '../../preview/PreviewContext';
import { calcRevTxt, filteredCases, kpiDefs, quoteTxt, sortCases, stCls, tasks } from './dashboardHelpers';
import { latest } from '../../domain/permissions';
import { OPPORTUNITY_TYPE_TOOLBAR_ORDER } from '../layout/Header';
import { KpiIcon, kpiSubLabel, VIEW_CARD_ICON, VIEW_TABLE_ICON } from './homepageHelpers';

const PAGE_SIZE = 6;

export function PricingCasesPage() {
  const { db, ui, setUi, user, openCase, deckBack, mode } = usePreview();
  const K = kpiDefs(user);
  const all = db.cases;
  const L = sortCases(filteredCases(all, ui.f, user), ui.sortBy ?? 'updated');
  const pages = Math.max(1, Math.ceil(L.length / PAGE_SIZE));
  const pg = ui.pg >= pages ? 0 : ui.pg;
  const slice = L.slice(pg * PAGE_SIZE, pg * PAGE_SIZE + PAGE_SIZE);
  const T_ = tasks(user, all);

  const chips = Object.entries(ui.f).filter(([k, v]) => v !== '' && k !== 'kpi' && k !== 'q') as [string, string][];

  return (
    <>
      {mode === 'live' && all.length > 0 && (
        <div className="note i" style={{ marginBottom: 10 }}>
          Loaded <b>{all.length}</b> pricing case(s) from SQL Server. Names and status come from the API; Account, BU, and
          assignments show <span className="mut">—</span> until those fields are added to the backend.{' '}
          <b>Open a case</b> to load Onshore/Offshore resources.
        </div>
      )}
      {ui.navStack.length > 0 && (
        <button type="button" className="btn deck-back" title="Return to previous screen" onClick={() => deckBack()}>
          ← Back
        </button>
      )}
      <div className="kpis" role="group" aria-label="Filters by count">
        {K.map((k, i) => (
          <button
            key={k[0]}
            type="button"
            className={`kpi ${ui.f.kpi === i ? 'on' : ''}`}
            aria-pressed={ui.f.kpi === i}
            onClick={() => setUi({ f: { ...ui.f, kpi: ui.f.kpi === i ? -1 : i }, pg: 0 })}
          >
            <b>{all.filter(k[1]).length}</b>
            <span>{k[0]}</span>
            <small className="pt-kpi-sub">{kpiSubLabel(k[0])}</small>
            <KpiIcon label={k[0]} />
          </button>
        ))}
      </div>
      <div className="tb">
        <label className="type-dropdown">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
            <path d="M3 4h18l-7 8v7l-4 2v-9z" />
          </svg>
          <select
            id="opportunity-type-filter"
            aria-label="Filter opportunity type"
            value={ui.f.oppType}
            onChange={(e) => setUi({ f: { ...ui.f, oppType: e.target.value, kpi: -1, status: '' }, pg: 0 })}
          >
            <option value="">All</option>
            {OPPORTUNITY_TYPE_TOOLBAR_ORDER.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </label>
        <div className="pt-search">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
            <circle cx="10" cy="10" r="7" />
            <path d="m15 15 6 6" />
          </svg>
          <input
            id="q"
            type="search"
            placeholder="Search case, opportunity, proposal, account"
            aria-label="Search cases"
            value={ui.f.q}
            onChange={(e) => setUi({ f: { ...ui.f, q: e.target.value }, pg: 0 })}
          />
        </div>
        <span className="sp" />
        <div role="group" aria-label="View">
          <button type="button" className={`btn ${ui.view === 'cards' ? 'p' : ''}`} title="Cards" onClick={() => setUi({ view: 'cards' })}>
            {VIEW_CARD_ICON}
            <span className="sr-only">Cards</span>
          </button>
          <button type="button" className={`btn ${ui.view === 'table' ? 'p' : ''}`} title="Table" onClick={() => setUi({ view: 'table' })}>
            {VIEW_TABLE_ICON}
            <span className="sr-only">Table</span>
          </button>
        </div>
      </div>
      {(chips.length > 0 || ui.f.kpi >= 0) && (
        <div className="chips">
          {chips.map(([k, v]) => (
            <button key={k} type="button" className="chip" onClick={() => setUi({ f: { ...ui.f, [k]: '' }, pg: 0 })}>
              {v} ×
            </button>
          ))}
          {ui.f.kpi >= 0 && K[ui.f.kpi] ? (
            <button type="button" className="chip" onClick={() => setUi({ f: { ...ui.f, kpi: -1 } })}>
              {K[ui.f.kpi][0]} ×
            </button>
          ) : null}
        </div>
      )}
      <div className="lay">
        <section className="ctr">
          {!L.length ? (
            <div className="note">
              {all.length
                ? 'No cases match the current filters.'
                : mode === 'live'
                  ? 'No pricing cases returned from FastAPI. Confirm sign-in, /pricing-cases?limit=100, and PriceTrack_Dev data on the API host.'
                  : 'No tasks assigned to you. (A legitimate empty queue — not a system failure.)'}
            </div>
          ) : ui.view === 'cards' ? (
            <div className="grid">
              {slice.map((c) => (
                <CaseCard
                  key={c.id}
                  c={c}
                  user={user}
                  db={db}
                  mode={mode}
                  onOpen={() => openCase(c.id)}
                  onClientCard={() => setUi({ clientCardId: c.id })}
                />
              ))}
            </div>
          ) : (
            <CaseTable rows={slice} user={user} db={db} onOpen={openCase} />
          )}
          <div className="pg pg-centered">
            <button type="button" className="btn" disabled={pg === 0} onClick={() => setUi({ pg: pg - 1 })}>
              Prev
            </button>
            <span>
              Page {pg + 1} / {pages}
            </span>
            <button type="button" className="btn" disabled={pg + 1 >= pages} onClick={() => setUi({ pg: pg + 1 })}>
              Next
            </button>
          </div>
        </section>
        <aside className="ap" aria-label="Needs my attention">
          <div className="pt-today">
            <span className="pt-ring">{T_.length}</span>
            <span>
              <b>Today</b>
              <br />
              {T_.length} actions in your scope
            </span>
          </div>
          <h3>
            Needs my attention <span className="pt-count amber">{T_.length}</span>
          </h3>
          <div className="pt-attention-label">
            <span className="pt-local-tab">This tab</span>
            <span className="pt-disabled-tab" title="Cross-module tasks are not available in this wireframe">
              Everything
            </span>
          </div>
          {T_.map(([c, label, anchor]) => (
            <button key={c.id + label} type="button" className="task" onClick={() => openCase(c.id, anchor)}>
              {label}
              <span className="lb">
                {c.acc} · {c.status}
              </span>
            </button>
          ))}
          {!T_.length && <div className="mut" style={{ padding: 10 }}>Nothing here needs you.</div>}
          <div className="pt-decisions">
            <h4>
              Decisions <small>Assigned reviews</small>
            </h4>
            {T_.filter(([c]) => AWAIT.includes(c.status)).map(([c, , anchor]) => (
              <button key={'dec-' + c.id} type="button" className="task" onClick={() => openCase(c.id, anchor)}>
                <span className="pt-dot" />
                {esc(c.opp)}
                <span className="lb">{esc(c.status)}</span>
              </button>
            ))}
            {!T_.filter(([c]) => AWAIT.includes(c.status)).length && (
              <div className="mut" style={{ padding: 12, fontSize: 10 }}>
                No review decisions assigned.
              </div>
            )}
          </div>
        </aside>
      </div>
    </>
  );
}

function CaseCard({
  c,
  user,
  db,
  mode,
  onOpen,
  onClientCard,
}: {
  c: import('../../domain/types').PricingCase;
  user: import('../../domain/types').DemoUser;
  db: import('../../domain/types').AppDatabase;
  mode: import('../../context/AppDataContext').AppDataMode;
  onOpen: () => void;
  onClientCard: () => void;
}) {
  const v = latest(c);
  const updated = fT(c.ev.reduce((a, e) => (e.ts > a ? e.ts : a), ''));
  const oppType = c.oppType || TYPES[1];

  return (
    <article className="cc compact-opportunity">
      <div className="compact-card-heading">
        <div className="compact-card-title">
          <b title={c.opp}>{esc(c.opp)}</b>
          <span className="compact-version">
            V{v.n} · {esc(v.state)}
          </span>
        </div>
        <small>
          {esc(c.id)} · Proposal: {esc(c.prop)}
        </small>
      </div>
      <div className="compact-card-content">
        <div className="compact-card-badges">
          <span className={typeChipClass(c)}>{oppType}</span>
          {c.oppType === TYPES[1] ? (
            <button
              type="button"
              className={`bd client-card-badge ${c.clientRateCard ? 'ok' : 'er'}`}
              disabled={!canViewClientCard(user.id) || !c.clientRateCard}
              title={
                !c.clientRateCard
                  ? 'Client rate card is unavailable'
                  : canViewClientCard(user.id)
                    ? 'View client rate-card requirements'
                    : 'Only EVP and Admin can open this reference'
              }
              onClick={(e) => {
                e.stopPropagation();
                onClientCard();
              }}
            >
              Client rate card · {c.clientRateCard ? 'Available' : 'Unavailable'}
            </button>
          ) : null}
          <span className={`bd ${stCls(c.status)}`}>{esc(c.status)}</span>
        </div>
        {mode === 'live' ? (
          <div className="compact-facts">
            <div>
              <span className="lb">Stage</span>
              <span>{esc(c.stage)}</span>
            </div>
            <div>
              <span className="lb">Case status</span>
              <span>{esc(c.status)}</span>
            </div>
            <div>
              <span className="lb">Opportunity ID</span>
              <span>{esc(c.oppId)}</span>
            </div>
            <div>
              <span className="lb">Draft resources</span>
              <span>
                {v.on.length + v.off.length
                  ? `${v.on.length} onshore · ${v.off.length} offshore (cached)`
                  : 'Open case to load from SQL Server'}
              </span>
            </div>
          </div>
        ) : (
          <>
            <div className="compact-account-line">
              <b title={c.acc}>{esc(c.acc)}</b>
              <strong>{money(c.src)}</strong>
            </div>
            <div className="compact-facts">
              <div>
                <span className="lb">Model</span>
                <span>{esc(c.model)}</span>
              </div>
              <div>
                <span className="lb">BU / Capability</span>
                <span>
                  {esc(c.bu)} · {esc(c.cap)}
                </span>
              </div>
              <div>
                <span className="lb">Client Partner</span>
                <span>
                  <i className="compact-avatar">{initials(c.cp)}</i>
                  {esc(c.cp)}
                </span>
              </div>
              <div>
                <span className="lb">Tech COE estimator</span>
                <span>
                  <i className="compact-avatar">{initials(c.est)}</i>
                  {esc(c.est)}
                </span>
              </div>
            </div>
            <div className="compact-commercial">
              <div>
                <span className="lb">Calculated revenue</span>
                <b>{calcRevTxt(c, user, db)}</b>
              </div>
              <div>
                <span className="lb">Approved quote</span>
                <b>{quoteTxt(c, user)}</b>
              </div>
            </div>
          </>
        )}
      </div>
      <div className="compact-card-footer">
        <span className="mut" title="Latest case update">
          Updated {updated}
        </span>
        <button type="button" className="btn p sm" title={`Open ${c.id}`} onClick={onOpen}>
          Open
        </button>
      </div>
    </article>
  );
}

function CaseTable({
  rows,
  user,
  db,
  onOpen,
}: {
  rows: import('../../domain/types').PricingCase[];
  user: import('../../domain/types').DemoUser;
  db: import('../../domain/types').AppDatabase;
  onOpen: (id: string) => void;
}) {
  return (
    <div className="tw">
      <table>
        <thead>
          <tr>
            <th>Case</th>
            <th>Opportunity / type</th>
            <th>Account</th>
            <th>Status</th>
            <th>Version status</th>
            <th>Model</th>
            <th>Capability</th>
            <th>BU</th>
            <th>Estimator</th>
            <th className="r">Opportunity amount</th>
            <th className="r">Calculated revenue</th>
            <th className="r">Approved quote</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {rows.map((c) => {
            const v = latest(c);
            const oppType = c.oppType || TYPES[1];
            return (
              <tr key={c.id}>
                <td>
                  {c.id}
                  <br />
                  <span className="mut">{c.prop}</span>
                </td>
                <td className="type-cell">
                  {esc(c.opp)}
                  <br />
                  <span className={typeChipClass(c)}>{oppType}</span>
                </td>
                <td>{esc(c.acc)}</td>
                <td>
                  <span className={`bd ${stCls(c.status)}`}>{c.status}</span>
                </td>
                <td>
                  V{v.n} {v.state}
                </td>
                <td>{esc(c.model)}</td>
                <td>{esc(c.cap)}</td>
                <td>{c.bu}</td>
                <td>{esc(c.est)}</td>
                <td className="r">{money(c.src)}</td>
                <td className="r">{calcRevTxt(c, user, db)}</td>
                <td className="r">{quoteTxt(c, user)}</td>
                <td>
                  <button type="button" className="btn p sm" onClick={() => onOpen(c.id)}>
                    Open
                  </button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
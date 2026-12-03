import { TYPES } from '../domain/constants';
import { esc } from '../domain/format';
import { isRenewal } from '../domain/deckHelpers';
import type { PricingCase, WorkCopy } from '../domain/types';
import { isRateCardNewBusinessExisting, isRateCardNewBusinessNew, isRateCardRenewal } from './liveRateCardType';
import { hideRenewalReviewForUser } from './liveRenewalPermissions';
import { RenewalWorkspace } from '../components/case/RenewalWorkspace';
import type { AppDatabase, DemoUser, Version } from '../domain/types';

function skillLocation(row: { location?: string }, c: PricingCase): string {
  const loc = (row.location ?? '').trim();
  if (loc) return loc;
  return (c.region ?? '').trim() || '—';
}

export function LiveNewBusinessSkillPanel({
  heading,
  c,
  work,
}: {
  heading: string;
  c: PricingCase;
  work: WorkCopy;
}) {
  const segments = [
    ['Onshore', work.on],
    ['Offshore', work.off],
  ] as const;
  const rowCount = work.on.length + work.off.length;

  return (
    <div className="path-panel live-effort-context">
      <h3>{esc(heading)}</h3>
      {rowCount === 0 ? (
        <p className="mut">No skill requirements loaded from the working draft. Use the Onshore and Offshore tables below to add resources.</p>
      ) : (
        <div className="tw">
          <table className="skill-requirements">
            <thead>
              <tr>
                <th>Skill</th>
                <th>Experience</th>
                <th>Location</th>
                <th>Qty</th>
                <th>Months</th>
              </tr>
            </thead>
            <tbody>
              {segments.flatMap(([side, rows]) =>
                rows.map((r, i) => (
                  <tr key={`${side}-${r.id}-${i}`}>
                    <td>{esc(r.roleLabel || r.role || '—')}</td>
                    <td>{esc(r.exp || '—')}</td>
                    <td>{esc(skillLocation(r, c))}</td>
                    <td>{esc(r.ppl || '—')}</td>
                    <td>{esc(r.mo || '—')}</td>
                  </tr>
                )),
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export function LiveEffortPricingPanel({
  c,
  v,
  user,
  db,
  work,
  editable,
  uiUid,
  persist,
  onColaNote,
  onColaToast,
  renewalApi,
  onRenewalRefresh,
}: {
  c: PricingCase;
  v: Version;
  user: DemoUser;
  db: AppDatabase;
  work: WorkCopy;
  editable: boolean;
  uiUid: string;
  persist: () => void;
  onColaNote: () => void;
  onColaToast: (msg: string) => void;
  renewalApi?: import('./liveRenewalReviewState').RenewalReviewApi | null;
  onRenewalRefresh?: () => void;
}) {
  const rateCard = c.oppType;

  if (c.rateCardUnmapped) {
    return (
      <div className="path-panel live-effort-context">
        <div className="note e" role="alert">
          Rate Card Type could not be mapped from Salesforce opportunity type
          {c.sourceOpportunityType ? ` (“${esc(c.sourceOpportunityType)}”)` : ''}. Update [Opportunity Type] in
          sandbox_project-track or extend the Live mapping.
        </div>
      </div>
    );
  }

  if (isRateCardRenewal(rateCard) || isRenewal(c)) {
    if (hideRenewalReviewForUser(user)) return null;
    return (
      <RenewalWorkspace
        c={c}
        v={v}
        user={user}
        db={db}
        work={work}
        editable={editable}
        uiUid={uiUid}
        persist={persist}
        onColaNote={onColaNote}
        onToast={onColaToast}
        mode="live"
        renewalApi={renewalApi}
        onRenewalRefresh={onRenewalRefresh}
      />
    );
  }

  if (isRateCardNewBusinessExisting(rateCard)) {
    return <LiveNewBusinessSkillPanel heading={TYPES[1]} c={c} work={work} />;
  }

  if (isRateCardNewBusinessNew(rateCard)) {
    return <LiveNewBusinessSkillPanel heading={TYPES[2]} c={c} work={work} />;
  }

  return (
    <div className="path-panel live-effort-context">
      <p className="mut">Rate Card Type not available for this opportunity.</p>
    </div>
  );
}
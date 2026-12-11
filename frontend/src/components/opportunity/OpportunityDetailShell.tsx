import { useRef, type ReactNode } from 'react';
import { esc } from '../../domain/format';
import { stCls } from '../../domain/permissions';
import type { PricingCase, Version } from '../../domain/types';
import { mapCapturedVersionState } from '../../live/liveVersionLifecycle';

export function ReadOnlyAssignmentBanner({ message }: { message: string }) {
  return (
    <div className="note i role-opp-lock-banner" role="status">
      <svg className="role-opp-lock-icon" width="16" height="16" viewBox="0 0 16 16" aria-hidden fill="currentColor">
        <path d="M4 7V5a4 4 0 1 1 8 0v2h1a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V8a1 1 0 0 1 1-1h1zm1 0h6V5a3 3 0 0 0-6 0v2z" />
      </svg>
      <span>{message}</span>
    </div>
  );
}

export function RoleKpiMetric({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div>
      <small>{label}</small>
      <b>{value}</b>
    </div>
  );
}

export function OpportunityDetailShell({
  pageTitle,
  c,
  v,
  onBack,
  onClose,
  onHistory,
  versionStateLabel,
  caseStatusLabel,
  headerMode = 'approval',
  displayVersion,
  kpiStrip,
  readOnlyBanner,
  footerStatus,
  footerActions,
  children,
  ariaLabel,
  reviewerChrome = false,
}: {
  pageTitle: string;
  c: PricingCase;
  v: Version;
  onBack: () => void;
  onClose: () => void;
  onHistory?: () => void;
  versionStateLabel?: string;
  caseStatusLabel?: string;
  /** approval: case + version badges; hr_request: request status only */
  headerMode?: 'approval' | 'hr_request';
  displayVersion?: Version;
  kpiStrip: ReactNode;
  readOnlyBanner?: string | null;
  footerStatus: ReactNode;
  footerActions: ReactNode;
  children: ReactNode;
  ariaLabel: string;
  /** Tighter reviewer typography and tables (BU Head, EVP, CEO, Sales Lead, HR SPOCs). */
  reviewerChrome?: boolean;
}) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const versionRow = displayVersion ?? v;
  const vState = mapCapturedVersionState(versionStateLabel ?? versionRow.state);
  const vBadge =
    vState === 'Draft' ? 'wa' : vState === 'Approved' ? 'ok' : vState === 'Returned' ? 'er' : 'pu';
  const primaryStatus = caseStatusLabel ?? c.status;
  const statusBadgeCls = stCls(headerMode === 'hr_request' ? primaryStatus : caseStatusLabel ?? c.status);

  return (
    <div
      className={`win role-opp-win${reviewerChrome ? ' role-opp-reviewer-chrome' : ''}`}
      role="document"
      aria-label={ariaLabel}
    >
      <div className="wh">
        <button type="button" className="btn deck-back" onClick={onBack}>
          ← Back
        </button>
        <div>
          <h2>
            {esc(pageTitle)} · {esc(c.opp)}
          </h2>
          <div className="s">
            {esc(c.prop || '—')} · {esc(c.acc || '—')}
            {headerMode === 'approval' ? ` · Version V${versionRow.n}` : ''}
          </div>
        </div>
        {headerMode === 'hr_request' ? (
          <span className={`bd ${statusBadgeCls}`} title="Request status">
            {esc(primaryStatus)}
          </span>
        ) : (
          <>
            <span className={`bd ${stCls(c.status)}`} title="Case status">
              Case: {esc(c.status)}
            </span>
            <span className={`bd ${vBadge}`} title="Version status">
              V{versionRow.n}: {esc(vState)}
            </span>
          </>
        )}
        <span className="sp" style={{ flex: 1 }} />
        {onHistory ? (
          <button type="button" className="btn" onClick={onHistory}>
            History
          </button>
        ) : null}
        <button type="button" className="btn" aria-label="Close" onClick={onClose}>
          ✕ Close
        </button>
      </div>
      <div className="mini-metrics role-opp-kpis">{kpiStrip}</div>
      <div className="wb checks-folded">
        <div id="cs" className="role-opp-cs" ref={scrollRef}>
          {readOnlyBanner ? <ReadOnlyAssignmentBanner message={readOnlyBanner} /> : null}
          {children}
        </div>
      </div>
      <div className="ab role-opp-ab">
        <span className="subtitle role-opp-footer-status">{footerStatus}</span>
        <span className="sp" style={{ flex: 1 }} />
        <div className="role-opp-footer-actions">{footerActions}</div>
      </div>
    </div>
  );
}
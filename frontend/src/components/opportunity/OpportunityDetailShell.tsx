import type { ReactNode } from 'react';
import { esc } from '../../domain/format';

export function OpportunityDetailShell({
  title,
  statusLabel,
  onBack,
  children,
  footer,
}: {
  title: string;
  statusLabel: string;
  onBack: () => void;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <div className="role-opp-overlay">
      <header className="role-opp-header">
        <button type="button" className="btn ghost sm role-opp-back" onClick={onBack}>
          ← Back
        </button>
        <div className="role-opp-title-block">
          <h1>{esc(title)}</h1>
          <span className="bd mu role-opp-status">{esc(statusLabel)}</span>
        </div>
      </header>
      <div className="role-opp-scroll">{children}</div>
      {footer ? <footer className="role-opp-footer">{footer}</footer> : null}
    </div>
  );
}
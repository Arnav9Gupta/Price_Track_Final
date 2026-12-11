import { useState, type ReactNode } from 'react';

const ICONS: Record<string, string> = {
  fin: '▣',
  eff: '☰',
  odc: '+',
  dev: '⚠',
  rev: '↺',
  cola: '%',
  util: '⏱',
  hr: '👤',
  doc: '📎',
  hist: '🕐',
};

export function CollapsibleSection({
  title,
  defaultOpen = false,
  children,
  id,
  iconKey,
  hideLeadingIcon = false,
}: {
  title: string;
  defaultOpen?: boolean;
  children: ReactNode;
  id?: string;
  iconKey?: string;
  /** Reviewer workspaces omit decorative heading icons. */
  hideLeadingIcon?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  const icon = iconKey ? ICONS[iconKey] ?? '▸' : '▸';
  return (
    <section className="sec role-opp-sec" id={id}>
      <button
        type="button"
        className={`cardh role-opp-sec-toggle${hideLeadingIcon ? ' role-opp-sec-toggle--plain' : ''}`}
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
      >
        {hideLeadingIcon ? null : (
          <span className="role-opp-sec-icon" aria-hidden>
            {icon}
          </span>
        )}
        <b>{title}</b>
        <span className="sp" style={{ flex: 1 }} />
        <span className="role-opp-chevron" data-open={open ? '1' : '0'} aria-hidden>
          ▾
        </span>
      </button>
      {open ? <div className="in2 role-opp-sec-body">{children}</div> : null}
    </section>
  );
}
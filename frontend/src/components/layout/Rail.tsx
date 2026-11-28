import type { ReactNode } from 'react';
import { usePreview } from '../../preview/PreviewContext';

function PtIcon({ children }: { children: ReactNode }) {
  return (
    <svg className="pt-icon" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
      {children}
    </svg>
  );
}

const GHOST_NAV = [
  {
    title: 'ProjectTrack module · visual only',
    label: 'Menu',
    children: <path d="M4 6h16M4 12h16M4 18h16" />,
  },
  {
    title: 'ProjectTrack module · visual only',
    label: 'Tasks',
    children: <path d="m4 12 5 5L20 6" />,
  },
  {
    title: 'ProjectTrack module · visual only',
    label: 'Projects',
    children: <path d="M6 10V5h12v5M4 10h16v12H4z" />,
  },
  {
    title: 'ProjectTrack module · visual only',
    label: 'Governance',
    children: <path d="m12 2 8 4v6-0c0 5-8 10-8 10S4 17 4 12V6z" />,
  },
  {
    title: 'ProjectTrack module · visual only',
    label: 'Documents',
    children: <path d="M6 2h8l6 6v14H6z" />,
  },
  {
    title: 'ProjectTrack module · visual only',
    label: 'Analytics',
    children: <path d="M3 3v18h18M7 16v-5m5 5V6m5 10v-7" />,
  },
] as const;

export function Rail() {
  const { ui, setUi } = usePreview();

  return (
    <nav id="rail" aria-label="Main">
      <button
        type="button"
        className={ui.page === 'cases' ? 'on' : ''}
        title="Pricing Cases"
        aria-label="Pricing Cases"
        onClick={() => !ui.open && setUi({ page: 'cases', menu: null })}
      >
        <svg
          className="pt-icon"
          width="16"
          height="16"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <rect x="3" y="3" width="7" height="7" rx="1" />
          <rect x="14" y="3" width="7" height="7" rx="1" />
          <rect x="3" y="14" width="7" height="7" rx="1" />
          <rect x="14" y="14" width="7" height="7" rx="1" />
        </svg>
      </button>
      {GHOST_NAV.map((item) => (
        <span key={item.label} className="pt-rail-ghost" title={item.title} aria-hidden="true">
          <PtIcon>{item.children}</PtIcon>
        </span>
      ))}
      <span className="pt-dock" title="Quick actions · visual only" aria-hidden="true">
        ＋ &nbsp; ◇ &nbsp; ⓘ
      </span>
    </nav>
  );
}
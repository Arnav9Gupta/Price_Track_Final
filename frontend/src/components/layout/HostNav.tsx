import type { ReactNode } from 'react';
import { usePreview } from '../../preview/PreviewContext';

const icon = (paths: ReactNode) => (
  <svg className="pt-icon" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {paths}
  </svg>
);

export function HostNav() {
  const { db, ui, mode } = usePreview();
  const caseCount = db.cases.length;
  const activeTitle = mode === 'live' ? 'Pricing Track' : 'Price Tracker';

  return (
    <div className={`nav ${mode === 'live' ? 'pt-live-hostnav' : ''}`} role="tablist">
      <div className="hostbar">
        {mode === 'live' ? null : (
          <>
            <span className="pt-tab pt-placeholder" title="Not part of this wireframe">
              {icon(
                <>
                  <circle cx="9" cy="8" r="3" />
                  <path d="M3 21v-3a6 6 0 0 1 12 0v3M17 5a3 3 0 0 1 0 6m1 4a5 5 0 0 1 3 4" />
                </>,
              )}
              PL Assignment <i className="pt-count amber">17</i>
            </span>
            <span className="pt-tab pt-placeholder" title="Not part of this wireframe">
              {icon(
                <>
                  <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M8 12h8M8 16h5" />
                </>,
              )}
              Create Project <i className="pt-count blue">4</i>
            </span>
            <span className="pt-tab pt-placeholder" title="Not part of this wireframe">
              {icon(<path d="M3 7V5h6l2 3h10l-3 12H3V7h18" />)}
              Projects <i className="pt-count green">17</i>
            </span>
          </>
        )}
        <b className="pt-tab pt-active">
          {icon(
            <>
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M8 12h8M8 16h5" />
            </>,
          )}
          {activeTitle} <i className="pt-count violet">{caseCount}</i>
        </b>
      </div>
      <div className="pt-tabtools">
        <span className="pt-tool pt-placeholder" title="Views are not part of this wireframe">
          {icon(<path d="M6 3h12v18l-6-4-6 4z" />)}
          Views⌄
        </span>
        <button type="button" className="btn" disabled={!ui.open} title="Open a pricing case to export">
          {icon(<path d="M12 3v12m-4-4 4 4 4-4M4 16v5h16v-5" />)}
          Export
        </button>
        <span className="pt-tool pt-placeholder" title="Live refresh is not connected">
          {icon(
            <>
              <path d="M20 10a8 8 0 0 0-14-5L3 8m0-5v5h5M4 14a8 8 0 0 0 14 5l3-3m0 5v-5h-5" />
            </>,
          )}
        </span>
        <span className="pt-shortcut">⌘K</span>
        <span className="pt-placeholder">
          {icon(
            <>
              <rect x="2" y="5" width="20" height="14" rx="2" />
              <path d="M5 9h1m3 0h1m3 0h1m3 0h1M5 12h1m3 0h1m3 0h1m3 0h1M6 16h12" />
            </>,
          )}
        </span>
        <span className="pt-old">Old dashboard</span>
      </div>
    </div>
  );
}
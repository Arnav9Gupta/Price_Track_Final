import { TYPES } from '../../domain/constants';
import { adminAreas } from '../../domain/permissions';
import { usePreview } from '../../preview/PreviewContext';
import { useAppDataOptional } from '../../context/AppDataContext';
import { PROJECT_TRACK_LOGO_DATA_URL } from '../../assets/projectTrackLogo';
import { HostNav } from './HostNav';

export function Header() {
  const { ui, setUi, db, user, ask, pushNav, mode } = usePreview();
  const liveCtx = useAppDataOptional();
  const nn = db.notifs.filter((n) => n.to === user.name && !n.read).length;
  const areas =
    mode === 'live' ? (liveCtx?.liveAdminAreas ?? []) : adminAreas(ui.uid);

  const showAbout = () => {
    void ask(
      mode === 'live' ? 'Price Tracker · live' : 'Price Tracker · demo',
      mode === 'live'
        ? 'Connected to FastAPI and SQL Server. Dashboard and case workspaces load authorized API data only. Approval and agreement persistence remain blocked where backend contracts are unverified.'
        : 'Synthetic opportunity data and GM references. Approvals follow opportunity value and GM. Onshore/offshore CM targets are 50%; expected GM references stay fixed at 35% and 40%. No live integrations are connected.',
      [{ label: 'Close', value: 'ok' }],
    );
  };

  const goAdmin = () => {
    if (ui.open) return;
    pushNav();
    setUi({ page: 'admin', menu: null });
  };

  return (
    <>
      <header id="hd">
        <div className="brand">
          {mode !== 'live' ? (
            <span className="pt-hamburger" title="ProjectTrack navigation" aria-hidden="true">
              <svg className="pt-icon" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
                <path d="M4 6h16M4 12h16M4 18h16" />
              </svg>
            </span>
          ) : null}
          <img src={PROJECT_TRACK_LOGO_DATA_URL} width={74} height={38} alt="" style={{ objectFit: 'contain', marginRight: 12 }} />
          {mode === 'live' ? (
            <strong>Pricing Track</strong>
          ) : (
            <>
              <strong>Project Track</strong> <span className="mut">/</span> Price Track
            </>
          )}
        </div>
        <span className="sp" />
        {mode === 'live' ? <span className="pill">Live FastAPI</span> : null}
        <button type="button" className="btn sm pt-demo" onClick={showAbout}>
          {mode === 'live' ? 'Live ⓘ' : 'Demo ⓘ'}
        </button>
        <span className="pt-theme" title="Light mode">
          <svg className="pt-icon" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <circle cx="12" cy="12" r="4" />
            <path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5" />
          </svg>
        </span>
        {areas.length > 0 && (
          <button type="button" className="ib" title="Administration" aria-label="Administration" onClick={goAdmin}>
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="m9 3-.5 3-2 1.2L3.6 6l-2 3.5L4 11v2l-2.4 1.5 2 3.5 2.9-1.2 2 1.2.5 3h4l.5-3 2-1.2 2.9 1.2 2-3.5L18 13v-2l2.4-1.5-2-3.5-2.9 1.2-2-1.2L13 3z" />
              <circle cx="11" cy="12" r="3" />
            </svg>
          </button>
        )}
        <button
          type="button"
          className="ib"
          aria-label={`Notifications (${nn} unread)`}
          onClick={() => setUi({ menu: ui.menu === 'bell' ? null : 'bell' })}
        >
          <svg className="pt-icon" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M15 17h5l-1.4-1.4A2 2 0 0 1 18 14.2V11a6 6 0 1 0-12 0v3.2c0 .5-.2 1-.6 1.4L4 17h5" />
            <path d="M10 20a2 2 0 0 0 4 0" />
          </svg>
          {nn > 0 && <span className="n">•</span>}
        </button>
        <div className="user-meta">
          <b>{user.name}</b>
          <span title={mode === 'live' ? 'Authenticated SQL user' : 'Demo identity ID'}>
            {mode === 'live' ? `${user.id} · ${user.role}` : `${user.id} · ${user.role}`}
          </span>
        </div>
        <button
          type="button"
          className="av"
          aria-label={mode === 'live' ? `Profile menu: ${user.name}` : `Profile and demo identity: ${user.name}`}
          onClick={() => setUi({ menu: ui.menu === 'prof' ? null : 'prof' })}
        >
          {user.name
            .split(' ')
            .map((x) => x[0])
            .join('')
            .slice(0, 2)}
        </button>
      </header>
      <HostNav />
    </>
  );
}

export const OPPORTUNITY_TYPE_TOOLBAR_ORDER = [TYPES[0], TYPES[2], TYPES[1]] as const;
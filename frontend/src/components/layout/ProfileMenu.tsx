import { useEffect, useRef } from 'react';
import { USERS } from '../../domain/constants';
import { defaultFilters } from '../../state/defaultUi';
import { usePreview } from '../../preview/PreviewContext';
import { LOCAL_DEV_PERSONAS } from '../../live/localDevPersonas';
import { switchDevPersona } from '../../services/liveApiAdapter';

export function ProfileMenu() {
  const { ui, setUi, db, setDb, user, resetAll, closeCase, openCase, mode, signOut, liveSessionEmail } = usePreview();
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!ui.menu) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setUi({ menu: null });
    };
    const onPointer = (e: MouseEvent) => {
      const target = e.target as Node;
      if (menuRef.current?.contains(target)) return;
      if ((e.target as Element).closest?.('.av, button.ib[aria-label*="Notifications"]')) return;
      setUi({ menu: null });
    };
    document.addEventListener('keydown', onKey);
    document.addEventListener('mousedown', onPointer);
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('mousedown', onPointer);
    };
  }, [ui.menu, setUi]);

  if (!ui.menu) return <div id="menu" ref={menuRef} />;

  if (ui.menu === 'bell') {
    const list = db.notifs.filter((n) => n.to === user.name).sort((a, b) => b.ts.localeCompare(a.ts));
    return (
      <div id="menu" ref={menuRef}>
        <div className="mn">
          <h4>Notifications for {user.name} only</h4>
          {list.map((n) => (
            <button
              key={n.id}
              type="button"
              className={`mi ${n.read ? '' : 'on'}`}
              onClick={() => {
                n.read = true;
                setDb((d) => ({ ...d }));
                setUi({ menu: null, page: 'cases' });
                closeCase();
                openCase(n.caseId, n.anchor);
              }}
            >
              <span>
                {!n.read && '● '}
                {n.txt}
                <small>
                  {n.caseId} · synthetic
                </small>
              </span>
            </button>
          ))}
          {!list.length && <div className="mut" style={{ padding: 8 }}>No notifications.</div>}
          <div className="mut" style={{ padding: 6, fontSize: 11 }}>
            Preview only — in-app only; no email.
          </div>
        </div>
      </div>
    );
  }

  if (mode === 'live') {
    const activeEmail = liveSessionEmail?.toLowerCase() ?? null;
    return (
      <div id="menu" ref={menuRef}>
        <div className="mn">
          <h4>Signed in (development)</h4>
          <div style={{ padding: '4px 6px' }}>
            <b>{activeEmail ?? user.name}</b>
            <br />
            <small className="mut">
              User ID: {user.id}
              <br />
              {user.role}
            </small>
          </div>
          <h4>Development persona</h4>
          {LOCAL_DEV_PERSONAS.map((p) => (
            <button
              key={p.email}
              type="button"
              className={`mi ${activeEmail === p.email.toLowerCase() ? 'on' : ''}`}
              onClick={() => {
                if (activeEmail === p.email.toLowerCase()) return;
                void switchDevPersona(p.email)
                  .then(() => {
                    closeCase();
                    window.location.reload();
                  })
                  .catch(() => {
                    window.location.reload();
                  });
              }}
            >
              <span>
                <b>{p.name}</b>
                <small>{p.role}</small>
              </span>
            </button>
          ))}
          <p className="mut" style={{ padding: '4px 6px', fontSize: 11 }}>
            Persona switch updates the selected FastAPI session identity. The authenticated actor is preserved in the
            session when switching between development accounts.
          </p>
          <div style={{ padding: '4px 6px' }}>
            <button type="button" className="btn" onClick={() => void signOut?.()}>
              Sign out
            </button>
          </div>
          <div style={{ padding: '4px 6px' }}>
            <button type="button" className="btn" onClick={() => void resetAll()}>
              Refresh cases from API
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div id="menu" ref={menuRef}>
      <div className="mn">
        <h4>Demo identity — simulates access, not authentication</h4>
        {USERS.map((x) => (
          <button
            key={x.id}
            type="button"
            className={`mi ${x.id === ui.uid ? 'on' : ''}`}
            onClick={() => {
              closeCase();
              setUi({
                uid: x.id,
                f: defaultFilters(),
                pg: 0,
                page: 'cases',
                menu: null,
                adm: null,
              });
            }}
          >
            <span>
              <b>{x.name}</b>
              <small>{x.role}</small>
            </span>
          </button>
        ))}
        <h4>Profile (Preview)</h4>
        <div style={{ padding: '4px 6px' }}>
          <b>{user.name}</b> · {user.role}
          <br />
          {user.cls === 'hr' ? (
            <span className="mut">HR role: no commercial or cost visibility.</span>
          ) : (
            <label>
              <input
                type="checkbox"
                checked={!!db.costPerm[user.id]}
                onChange={(e) => {
                  setDb((d) => ({ ...d, costPerm: { ...d.costPerm, [user.id]: e.target.checked } }));
                }}
              />{' '}
              Financial (cost) permission — separate from role
            </label>
          )}
        </div>
        <h4>Preview data</h4>
        <div className="mut" style={{ padding: '4px 6px', fontSize: 11 }}>
          Synthetic fixtures only. State stays in this browser (localStorage). Not real pricing data.
        </div>
        <div style={{ padding: '4px 6px' }}>
          <button type="button" className="btn d" onClick={resetAll}>
            Reset demo data
          </button>
        </div>
      </div>
    </div>
  );
}
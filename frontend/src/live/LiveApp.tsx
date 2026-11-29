import { useEffect, useState } from 'react';
import { AppShell } from '../app/AppShell';
import { useToast } from '../components/common/Toast';
import { fetchSession, formatApiError, liveState, login } from '../services/liveApiAdapter';
import { LiveProvider } from './LiveContext';

export function LiveApp() {
  const { toast, Toast } = useToast();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [authReady, setAuthReady] = useState(false);
  const [checking, setChecking] = useState(true);
  const [sessionEmail, setSessionEmail] = useState('Signed-in user');

  useEffect(() => {
  let cancelled = false;
    (async () => {
      try {
        const session = await fetchSession();
        if (!cancelled) {
          if (session.email) setSessionEmail(session.email);
          setAuthReady(true);
        }
      } catch {
        if (!cancelled) setAuthReady(false);
      } finally {
        if (!cancelled) setChecking(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  if (checking) {
    return (
      <main id="main">
        <div className="note i" role="status">
          Connecting to FastAPI…
        </div>
      </main>
    );
  }

  if (!authReady || !liveState.authenticated) {
    return (
      <>
        <main id="main">
          <div className="pt-admin-card" style={{ maxWidth: 430, margin: '12vh auto', padding: 24 }}>
            <div className="eyebrow">Live mode</div>
            <h1>Sign in to Price Track</h1>
            {error && (
              <div className="note e" role="alert">
                {error}
              </div>
            )}
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                setError('');
                try {
                  await login(email, password);
                  setSessionEmail(email.trim() || 'Signed-in user');
                  setAuthReady(true);
                } catch (err) {
                  setError(formatApiError(err));
                }
              }}
            >
              <label>
                Email
                <br />
                <input
                  className="in"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  autoComplete="username"
                />
              </label>
              <br />
              <label>
                Password
                <br />
                <input
                  className="in"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  autoComplete="current-password"
                />
              </label>
              <br />
              <button className="btn p" type="submit">
                Sign in
              </button>
            </form>
            <p className="mut" style={{ marginTop: 12, fontSize: 12 }}>
              After sign-in, the full Price Track workspace uses SQL Server data through FastAPI. Use{' '}
              <code>npm run dev</code> for Preview Mode without a backend.
            </p>
          </div>
        </main>
        {Toast}
      </>
    );
  }

  return (
    <LiveProvider toast={toast} sessionEmail={sessionEmail}>
      <AppShell />
      {Toast}
    </LiveProvider>
  );
}
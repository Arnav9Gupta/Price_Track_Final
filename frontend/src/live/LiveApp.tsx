import { useEffect, useState } from 'react';
import {
  fetchSession,
  liveState,
  loadOpportunities,
  loadPricingCases,
  login,
  logout,
} from '../services/liveApiAdapter';

/**
 * Live mode shell — FastAPI authentication and list views.
 * Preserves legacy integration paths; does not fall back to preview data on failure.
 */
export function LiveApp() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [cases, setCases] = useState<unknown[]>([]);
  const [opportunities, setOpportunities] = useState<unknown[]>([]);

  useEffect(() => {
    (async () => {
      try {
        await fetchSession();
        const [c, o] = await Promise.all([loadPricingCases(), loadOpportunities()]);
        setCases(c);
        setOpportunities(o);
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  if (loading) {
    return <main id="main"><div className="note i" role="status">Connecting to FastAPI…</div></main>;
  }

  if (!liveState.authenticated) {
    return (
      <main id="main">
        <div className="pt-admin-card" style={{ maxWidth: 430, margin: '12vh auto', padding: 24 }}>
          <div className="eyebrow">Live mode</div>
          <h1>Sign in to Price Track</h1>
          {error && <div className="note e" role="alert">{error}</div>}
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setError('');
              try {
                await login(email, password);
                const [c, o] = await Promise.all([loadPricingCases(), loadOpportunities()]);
                setCases(c);
                setOpportunities(o);
              } catch (err) {
                setError(err instanceof Error ? err.message : String(err));
              }
            }}
          >
            <label>
              Email
              <br />
              <input className="in" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="username" />
            </label>
            <br />
            <label>
              Password
              <br />
              <input className="in" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" />
            </label>
            <br />
            <button className="btn p" type="submit">
              Sign in
            </button>
          </form>
          <p className="mut" style={{ marginTop: 12, fontSize: 12 }}>
            Live mode requires SQL Server-backed FastAPI. Use <code>npm run dev</code> for Preview Mode on MSI without SQL Server.
          </p>
        </div>
      </main>
    );
  }

  return (
    <>
      <header id="hd">
        <div className="brand">
          <div className="logo">C5i</div> Project Track / Price Track
        </div>
        <span className="pill">Live FastAPI</span>
        <span className="sp" />
        <button type="button" className="btn" onClick={() => logout().then(() => window.location.reload())}>
          Sign out
        </button>
      </header>
      <div id="wrap">
        <nav id="rail" aria-label="Main" />
        <main id="main">
          <div className="pt-admin-header">
            <h1>Pricing Cases (live API)</h1>
          </div>
          <div className="tw">
            <table>
              <thead>
                <tr>
                  <th>Case ID</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {(cases as { case_id?: string; case_status?: string }[]).map((c) => (
                  <tr key={String(c.case_id)}>
                    <td>{c.case_id}</td>
                    <td>{c.case_status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="pt-admin-header" style={{ marginTop: 24 }}>
            <h1>Opportunities</h1>
          </div>
          <StorageNotice count={opportunities.length} />
        </main>
      </div>
    </>
  );
}

function StorageNotice({ count }: { count: number }) {
  return <p className="mut">{count} opportunity record(s) from API. Full case workspace UI remains on the Preview build until live mapping is extended.</p>;
}
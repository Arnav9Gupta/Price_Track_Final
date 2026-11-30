import { useState } from 'react';

export function ScenarioFinancialNotice({
  blockers,
  warnings,
}: {
  blockers?: string[] | null;
  warnings?: string[] | null;
}) {
  const [open, setOpen] = useState(false);
  const b = (blockers ?? []).filter(Boolean);
  const w = (warnings ?? []).filter(Boolean);
  if (!b.length && !w.length) return null;
  return (
    <div className="scenario-financial-notice note wa" style={{ margin: '8px 16px', fontSize: 12 }}>
      <button type="button" className="btn sm" aria-expanded={open} onClick={() => setOpen((v) => !v)}>
        {open ? '▾' : '▸'} Financial preview limited
        {b.length ? ` · ${b.length} blocker(s)` : ''}
      </button>
      {open ? (
        <ul className="mut" style={{ margin: '8px 0 0', paddingLeft: 18 }}>
          {b.map((line) => (
            <li key={line}>{line}</li>
          ))}
          {w.map((line) => (
            <li key={`w-${line}`}>{line}</li>
          ))}
        </ul>
      ) : (
        <span className="mut" style={{ marginLeft: 8 }}>
          {b[0]}
          {b.length > 1 ? ` (+${b.length - 1} more)` : ''}
        </span>
      )}
    </div>
  );
}
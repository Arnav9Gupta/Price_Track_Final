import { esc } from '../../domain/format';
import { latest } from '../../domain/permissions';
import { findCase, viewVersion } from '../../preview/previewActions';
import { usePreview } from '../../preview/PreviewContext';

export function ClientRateCardModal() {
  const { ui, setUi, db } = usePreview();
  if (!ui.clientCardId) return null;
  const c = findCase(db, ui.clientCardId);
  if (!c) return null;
  const v = ui.open?.id === c.id && ui.open ? viewVersion(c, ui.open) : latest(c);
  return (
    <dialog id="dlg-client-card" open onClick={(e) => e.target === e.currentTarget && setUi({ clientCardId: null })}>
      <h3 style={{ margin: '0 0 6px', fontSize: 14 }}>Client rate-card requirements</h3>
      <p>
        <b>{esc(c.acc)}</b>
      </p>
      <p className="mut">
        {c.clientRateCard
          ? 'Client rate card is available for this synthetic customer.'
          : 'No client rate card is available for this synthetic customer.'}
      </p>
      <div className="tw">
        <table>
          <thead>
            <tr>
              <th>Skill</th>
              <th>Experience</th>
              <th>Location</th>
              <th>Quantity</th>
              <th>Months</th>
            </tr>
          </thead>
          <tbody>
            {v.on.concat(v.off).map((r, i) => (
              <tr key={r.id + i}>
                <td>{esc(r.role)}</td>
                <td>{esc(r.exp)}</td>
                <td>{esc(r.location || c.region)}</td>
                <td>{r.ppl}</td>
                <td>{r.mo}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 10 }}>
        <button type="button" className="btn p" onClick={() => setUi({ clientCardId: null })}>
          Close
        </button>
      </div>
    </dialog>
  );
}
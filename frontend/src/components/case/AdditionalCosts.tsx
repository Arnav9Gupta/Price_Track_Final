import { money } from '../../domain/format';
import { displayCatalogItemName } from '../../domain/displayText';
import { displayMoney } from '../../live/liveDisplay';
import { additionalNote, odcNumber, odcResult, rHasInput } from '../../domain/odc';
import { costOk } from '../../domain/permissions';
import type { AppDataMode } from '../../context/AppDataContext';
import type { AppDatabase, DemoUser, OdcRow } from '../../domain/types';

export function AdditionalCosts({
  rows,
  staged,
  editable,
  expanded,
  pending,
  user,
  db,
  onToggle,
  onField,
  onSave,
  mode = 'preview',
  saving = false,
}: {
  rows: OdcRow[];
  staged: OdcRow[];
  editable: boolean;
  expanded: boolean;
  pending: boolean;
  user: DemoUser;
  db: AppDatabase;
  onToggle: () => void;
  onField: (index: number, key: keyof OdcRow, value: string) => void;
  onSave: () => void;
  mode?: AppDataMode;
  saving?: boolean;
}) {
  const result = odcResult(staged);
  const visible = costOk(user, db, mode);
  const restricted = <span className="rs">Restricted</span>;

  const field = (i: number, key: 'quantity' | 'unitCost' | 'months', label: string) =>
    editable ? (
      <input
        className="ed n"
        type="number"
        min={0}
        step="any"
        value={staged[i][key]}
        onChange={(e) => onField(i, key, e.target.value)}
        aria-label={`${label} for ${staged[i].item}`}
      />
    ) : rHasInput(staged[i][key]) ? (
      String(staged[i][key])
    ) : (
      <span className="mut">—</span>
    );

  return (
    <div className="additional-costs" id="additional-costs">
      <button
        type="button"
        className="cardh odc-heading additional-toggle"
        aria-expanded={expanded}
        aria-controls="additional-costs-content"
        onClick={onToggle}
      >
        <b>Additional Costs</b>
        <span className={`bd ${editable ? 'pu' : 'mu'} additional-badge`}>{editable ? 'Editable' : 'Read-only'}</span>
        <span className="additional-chevron" aria-hidden="true">
          {expanded ? '▾' : '▸'}
        </span>
      </button>
      {expanded && (
        <div id="additional-costs-content">
          <div className="tw odc-wrap">
            <table className="odc-table">
              <thead>
                <tr>
                  {['Cost Item', 'Quantity', 'Unit Cost', 'Months', 'Total Cost', 'Notes'].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {staged.map((r, i) => (
                  <tr key={r.item}>
                    <td className="odc-item-name">{displayCatalogItemName(r.item)}</td>
                    <td className="r">{field(i, 'quantity', 'Quantity')}</td>
                    <td className="r">{visible ? field(i, 'unitCost', 'Unit Cost') : restricted}</td>
                    <td className="r">{field(i, 'months', 'Months')}</td>
                    <td className="r ro">
                      {visible
                        ? result.amounts[i] === null
                          ? result.missing.includes(i)
                            ? <span className="miss">Incomplete</span>
                            : displayMoney(0, mode)
                          : displayMoney(result.amounts[i], mode)
                        : restricted}
                    </td>
                    <td className="odc-fixed-note">{additionalNote(r)}</td>
                  </tr>
                ))}
                <tr className="tot">
                  <td colSpan={4}>
                    <b>Total Additional Costs</b>
                  </td>
                  <td className="r ro" data-additional-grand>
                    {visible
                      ? result.cost === null
                        ? <span className="miss">Incomplete</span>
                        : displayMoney(result.cost, mode)
                      : restricted}
                  </td>
                  <td />
                </tr>
              </tbody>
            </table>
          </div>
          {editable && (
            <div className="additional-actions">
              <button
                type="button"
                className="btn p sm"
                disabled={saving}
                title={saving ? 'Saving Additional Costs…' : undefined}
                onClick={(event) => {
                  event.preventDefault();
                  event.stopPropagation();
                  onSave();
                }}
              >
                {saving ? 'Saving…' : 'Save'}
              </button>
              {pending && (
                <span className="bd wa" role="status">
                  Unsaved changes
                </span>
              )}
              <span className="mut" style={{ fontSize: 11 }}>
                {mode === 'live' ? 'Saves Additional Costs only.' : 'Explicit Save commits Additional Costs (Preview Only).'}
              </span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
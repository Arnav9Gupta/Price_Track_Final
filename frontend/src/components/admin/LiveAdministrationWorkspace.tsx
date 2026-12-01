import { useEffect, useState } from 'react';
import { esc, fT } from '../../domain/format';
import {
  fetchApprovalPolicy,
  fetchAssignments,
  fetchAuditLog,
  fetchDataImport,
  fetchPricingMaster,
  fetchSystemStatus,
  fetchUsersAccess,
  type ApprovalPolicyPayload,
  type AssignmentsPayload,
  type AuditPayload,
  type DataImportPayload,
  type PricingMasterPayload,
  type SystemStatusPayload,
  type UsersAccessPayload,
} from '../../live/liveAdminApi';

function FinancialPermissionCell({ state }: { state: 'granted' | 'not_granted' | 'never_hr' }) {
  if (state === 'never_hr') {
    return <span className="mut">Never (HR)</span>;
  }
  const granted = state === 'granted';
  return (
    <span className={`pt-access-chip ${granted ? 'granted' : 'not-granted'}`} aria-label={granted ? 'Granted' : 'Not granted'}>
      {granted ? 'Granted' : 'Not granted'}
    </span>
  );
}

function LoadingBody() {
  return <p className="mut">Loading from PriceTrack_Dev…</p>;
}

function ErrorBody({ message }: { message: string }) {
  return <div className="note e">{esc(message)}</div>;
}

export function LiveAdministrationWorkspace({
  area,
}: {
  area: string;
}) {
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [users, setUsers] = useState<UsersAccessPayload | null>(null);
  const [assignments, setAssignments] = useState<AssignmentsPayload | null>(null);
  const [master, setMaster] = useState<PricingMasterPayload | null>(null);
  const [policy, setPolicy] = useState<ApprovalPolicyPayload | null>(null);
  const [dataImport, setDataImport] = useState<DataImportPayload | null>(null);
  const [status, setStatus] = useState<SystemStatusPayload | null>(null);
  const [audit, setAudit] = useState<AuditPayload | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError('');
    (async () => {
      try {
        if (area === 'Users & Access') setUsers(await fetchUsersAccess());
        else if (area === 'Assignments') setAssignments(await fetchAssignments());
        else if (area === 'Pricing Master') setMaster(await fetchPricingMaster());
        else if (area === 'Approval Policy') setPolicy(await fetchApprovalPolicy());
        else if (area === 'Data Import') setDataImport(await fetchDataImport());
        else if (area === 'System Status') setStatus(await fetchSystemStatus());
        else if (area === 'Audit') setAudit(await fetchAuditLog());
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load administration data');
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [area]);

  let body: React.ReactNode = null;
  if (loading) body = <LoadingBody />;
  else if (error) body = <ErrorBody message={error} />;
  else if (area === 'Users & Access' && users) {
    body = (
      <>
        <div className="note i" style={{ marginBottom: 8 }}>
          Financial permission is independent of job title — the Admin is <b>not</b> granted cost access by default.
        </div>
        {users.financial_keys_unverified ? (
          <p className="note" style={{ marginBottom: 8 }}>
            No verified financial permission keys in dbo.access_permission. Financial column reflects role grants only when keys
            exist.
          </p>
        ) : null}
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Role</th>
              <th>Simulated scope</th>
              <th>Financial permission</th>
            </tr>
          </thead>
          <tbody>
            {users.users.map((u) => (
              <tr key={u.user_id}>
                <td>{esc(u.name)}</td>
                <td>{esc(u.role)}</td>
                <td>{esc(u.scope)}</td>
                <td>
                  <FinancialPermissionCell state={u.financial_permission} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </>
    );
  } else if (area === 'Assignments' && assignments) {
    body = (
      <>
        <div className="note i" style={{ marginBottom: 8 }}>
          Single Tech COE owner and BU Head. Client Partner and Sales assignments are preserved in SQL but shown only in the
          database (read-only).
        </div>
        <table>
          <thead>
            <tr>
              <th>Case</th>
              <th>Tech COE (single owner)</th>
              <th>BU Head</th>
            </tr>
          </thead>
          <tbody>
            {assignments.cases.map((c) => (
              <tr key={c.case_id}>
                <td>{esc(c.case_display_id || `PC-${c.proposal_number ?? '—'}`)}</td>
                <td>{esc(c.tech_coe_name || 'Not assigned')}</td>
                <td>{esc(c.bu_head_name || 'Not assigned')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </>
    );
  } else if (area === 'Pricing Master' && master) {
    body = (
      <>
        {!master.configured ? (
          <div className="note e" style={{ marginBottom: 8 }}>
            No verified pricing master table with hourly costs was found in PriceTrack_Dev. Roster rows below are read-only;
            configure SQL using <code>local_dev_administration_inspection.sql</code>.
          </div>
        ) : (
          <p className="mut" style={{ marginBottom: 8 }}>
            Master rates from <code>pt.{esc(master.master_table || '—')}</code> (read-only).
          </p>
        )}
        <div className="tw master-cost-table">
          <table>
            <thead>
              <tr>
                <th>Category</th>
                <th>Role</th>
                <th>Experience</th>
                <th>Cost $/hr</th>
              </tr>
            </thead>
            <tbody>
              {master.rates.map((r) => (
                <tr key={`${r.category}-${r.role}-${r.experience}`}>
                  <td>{esc(r.category)}</td>
                  <td>{esc(r.role)}</td>
                  <td>{esc(r.experience)}</td>
                  <td className="r">{r.cost_per_hour != null ? esc(r.cost_per_hour) : <span className="mut">—</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <h4 style={{ marginTop: 16 }}>Regional COLA</h4>
        {master.cola.length === 0 ? (
          <p className="mut">No regional COLA table verified in PriceTrack_Dev.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Region</th>
                <th>COLA %</th>
                <th>Set by</th>
              </tr>
            </thead>
            <tbody>
              {master.cola.map((r) => (
                <tr key={r.region || 'row'}>
                  <td>{esc(r.region || '—')}</td>
                  <td>{r.cola_pct != null ? esc(String(r.cola_pct)) : '—'}</td>
                  <td>{esc(r.set_by)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </>
    );
  } else if (area === 'Approval Policy' && policy) {
    const bands = policy.governance_active && policy.verified_bands.length ? policy.verified_bands : policy.reference_bands;
    const bandLabel = policy.governance_active && policy.verified_bands.length ? 'Verified SQL governance' : 'Reference requirements';
    body = (
      <>
        <p className="mut">{esc(policy.value_basis)}</p>
        {policy.discrepancy_note ? <div className="note" style={{ marginBottom: 8 }}>{esc(policy.discrepancy_note)}</div> : null}
        <h4>{bandLabel}</h4>
        <table className="approval-policy-table">
          <thead>
            <tr>
              <th>Opportunity value</th>
              <th>GM condition</th>
              <th>Required approval sequence</th>
            </tr>
          </thead>
          <tbody>
            {bands.map((row) => (
              <tr key={row.opportunity_value + row.sequence}>
                <td>{esc(row.opportunity_value)}</td>
                <td>{esc(row.gm_condition)}</td>
                <td>{esc(row.sequence)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <h4 style={{ marginTop: 16 }}>Delivery margin references</h4>
        <table>
          <thead>
            <tr>
              <th>Location</th>
              <th>CM target</th>
              <th>Expected GM — fixed</th>
            </tr>
          </thead>
          <tbody>
            {policy.delivery_margins.map((m) => (
              <tr key={m.location}>
                <td>{esc(m.location)}</td>
                <td>{m.cm_target_pct}%</td>
                <td>{m.expected_gm_pct}%</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mut" style={{ marginTop: 8, fontSize: 12 }}>
          Expected GM references are fixed and do not substitute for actual GM. Routing is not changed from this screen.
        </p>
      </>
    );
  } else if (area === 'Data Import' && dataImport) {
    body = (
      <>
        <div className="note i" style={{ marginBottom: 8 }}>
          Read-only integration status. No import trigger is exposed without a verified workflow.
        </div>
        <table>
          <tbody>
            <tr>
              <th scope="row">Salesforce source database</th>
              <td>{esc(dataImport.salesforce_database)}</td>
            </tr>
            <tr>
              <th scope="row">Price Track database</th>
              <td>{esc(dataImport.price_track_database)}</td>
            </tr>
            <tr>
              <th scope="row">Salesforce opportunity rows (readable)</th>
              <td>{dataImport.salesforce_opportunity_rows ?? 'Unavailable'}</td>
            </tr>
            <tr>
              <th scope="row">Pricing cases in PriceTrack_Dev</th>
              <td>{dataImport.pricing_case_rows ?? 'Unavailable'}</td>
            </tr>
            <tr>
              <th scope="row">Import log table</th>
              <td>{esc(dataImport.import_log_table || 'Not configured')}</td>
            </tr>
            <tr>
              <th scope="row">Last successful refresh</th>
              <td>{dataImport.last_import_at ? fT(dataImport.last_import_at) : 'Not recorded'}</td>
            </tr>
          </tbody>
        </table>
      </>
    );
  } else if (area === 'System Status' && status) {
    body = (
      <table>
        <thead>
          <tr>
            <th>Component</th>
            <th>Status</th>
            <th>Kind</th>
          </tr>
        </thead>
        <tbody>
          {status.components.map((row) => (
            <tr key={row.component}>
              <td>{esc(row.component)}</td>
              <td>{esc(row.status)}</td>
              <td>{esc(row.kind)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    );
  } else if (area === 'Audit' && audit) {
    body = (
      <>
        <div className="note i" style={{ marginBottom: 8 }}>
          Read-only events from pt.case_event. Cost values never appear in history.
        </div>
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>Case</th>
              <th>Actor</th>
              <th>Event</th>
              <th>Detail</th>
            </tr>
          </thead>
          <tbody>
            {audit.events.length === 0 ? (
              <tr>
                <td colSpan={5} className="mut">
                  No persisted audit events found.
                </td>
              </tr>
            ) : (
              audit.events.map((e, i) => (
                <tr key={`${e.occurred_at}-${i}`}>
                  <td>{e.occurred_at ? fT(e.occurred_at) : '—'}</td>
                  <td>{esc(e.case_display_id || '—')}</td>
                  <td>{esc(e.actor_name || '—')}</td>
                  <td>{esc(e.event_type || '—')}</td>
                  <td style={{ whiteSpace: 'normal' }}>{esc(JSON.stringify(e.detail) !== '{}' ? JSON.stringify(e.detail) : '—')}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
        {!audit.export_supported ? (
          <p className="mut" style={{ marginTop: 8, fontSize: 12 }}>
            Export audit CSV is not enabled in Live Mode until backend authorization is verified.
          </p>
        ) : null}
      </>
    );
  }

  return <>{body}</>;
}
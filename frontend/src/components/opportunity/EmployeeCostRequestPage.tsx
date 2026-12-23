import { useEffect, useMemo, useState } from 'react';
import { esc } from '../../domain/format';
import type { AppDatabase, DemoUser, PricingCase, Version } from '../../domain/types';
import type { AppDataMode } from '../../context/AppDataContext';
import { caseUserLabel } from '../../domain/caseDisplay';
import { CollapsibleSection } from './CollapsibleSection';
import { OpportunityDetailShell, RoleKpiMetric } from './OpportunityDetailShell';
import { WorkflowStatusTracker } from './WorkflowStatusTracker';
import { RoleCaseSummary } from './RoleCaseSummary';
import { usesReviewerWorkspaceChrome } from './roleWorkspaceUi';
import { SOURCE_BADGE_ASSIGNMENT } from './caseSummaryBadges';
import {
  fetchHrEmployeeCostWorkspace,
  postHrEmployeeCostSaveDraft,
  postHrEmployeeCostSubmit,
  type HrEmployeeCostWorkspace,
} from '../../services/liveApiAdapter';
import { submitHrPrice } from '../../preview/previewActions';
import { WorkflowActionModal } from './WorkflowActionModal';

type EmployeeRow = {
  line_id?: string;
  employee_ref?: string;
  designation?: string;
  delivery_side?: string;
  requested_information?: string;
  annual_ctc?: number | null;
  cost_per_hr?: number | null;
  response_status?: string;
};

export function EmployeeCostRequestPage({
  c,
  v,
  user,
  db,
  mode,
  onBack,
  onClose,
  persist,
  toast,
}: {
  c: PricingCase;
  v: Version;
  user: DemoUser;
  db: AppDatabase;
  mode: AppDataMode;
  onBack: () => void;
  onClose: () => void;
  persist: () => void;
  toast?: (message: string) => void;
}) {
  const [api, setApi] = useState<HrEmployeeCostWorkspace | null>(null);
  const [employees, setEmployees] = useState<EmployeeRow[]>([]);
  /** Retained HR narrative details (persisted on Save Draft / Submit). */
  const [hrDetails, setHrDetails] = useState('');
  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [uploadModalDraft, setUploadModalDraft] = useState('');
  const [submitConfirmOpen, setSubmitConfirmOpen] = useState(false);
  const [hrBusy, setHrBusy] = useState(false);
  const [hrActionError, setHrActionError] = useState<string | null>(null);
  const [loadErr, setLoadErr] = useState<string | null>(null);

  useEffect(() => {
    if (mode !== 'live') return;
    let cancelled = false;
    void fetchHrEmployeeCostWorkspace(c.id)
      .then((body) => {
        if (cancelled) return;
        setApi(body);
        const req = body.request;
        setEmployees(Array.isArray(req?.employees) ? req!.employees : []);
        setHrDetails(String(req?.hr_comments ?? ''));
      })
      .catch((e) => {
        if (!cancelled) setLoadErr(e instanceof Error ? e.message : 'Unable to load HR request');
      });
    return () => {
      cancelled = true;
    };
  }, [c.id, mode, user.id]);

  const previewState = useMemo(() => buildPreviewHrState(c, v, user), [c, v, user]);
  const canEdit = mode === 'live' ? Boolean(api?.can_edit) : previewState.canEdit;
  const summary = {
    requested_employees:
      mode === 'live' && api?.summary ? api.summary.requested_employees : previewState.requestedCount,
    details_provided:
      mode === 'live' && api?.summary ? api.summary.details_provided : previewState.providedCount,
    pending_details:
      mode === 'live' && api?.summary ? api.summary.pending_details : previewState.pendingCount,
  };
  const meta = mode === 'live' ? api?.request : previewState.meta;
  const hasRequestContext = Boolean(meta) || (mode === 'live' && api?.has_active_request) || previewState.assigned;
  const assignedHr = meta?.assigned_hr_spoc?.trim() ? String(meta.assigned_hr_spoc) : null;
  const requestStatus =
    mode === 'live'
      ? api?.request?.status ?? (api?.has_active_request ? 'Assigned' : 'No active request')
      : previewState.statusLabel;

  const hrPayload = () => ({ employees, hr_comments: hrDetails, documents: [] as never[] });

  const onSaveDraft = async () => {
    if (!canEdit || hrBusy) return;
    if (mode === 'live') {
      setHrBusy(true);
      setHrActionError(null);
      try {
        await postHrEmployeeCostSaveDraft(c.id, hrPayload());
        const refreshed = await fetchHrEmployeeCostWorkspace(c.id);
        setApi(refreshed);
        setHrDetails(String(refreshed.request?.hr_comments ?? hrDetails));
        toast?.('HR draft saved');
      } catch (e) {
        const msg = e instanceof Error ? e.message : 'Could not save HR draft';
        setHrActionError(msg);
        toast?.(msg);
      } finally {
        setHrBusy(false);
      }
      return;
    }
    previewState.savePreview(db, employees, hrDetails, persist);
    toast?.('HR draft saved (Preview Only)');
  };

  const onSubmitConfirmed = async () => {
    if (!canEdit || hrBusy) return;
    if (!hrDetails.trim()) {
      setHrActionError('Enter HR details before submitting');
      return;
    }
    if (mode === 'live') {
      setHrBusy(true);
      setHrActionError(null);
      try {
        await postHrEmployeeCostSubmit(c.id, hrPayload());
        const refreshed = await fetchHrEmployeeCostWorkspace(c.id);
        setApi(refreshed);
        setSubmitConfirmOpen(false);
        toast?.('HR details submitted');
      } catch (e) {
        const msg = e instanceof Error ? e.message : 'Submission failed';
        setHrActionError(msg);
        toast?.(msg);
      } finally {
        setHrBusy(false);
      }
      return;
    }
    previewState.submitPreview(db, employees, hrDetails, persist);
    setSubmitConfirmOpen(false);
    toast?.('HR details submitted (Preview Only)');
  };

  const openUploadModal = () => {
    setUploadModalDraft(hrDetails);
    setUploadModalOpen(true);
    setHrActionError(null);
  };

  const cancelUploadModal = () => {
    setUploadModalOpen(false);
    setUploadModalDraft('');
  };

  const saveUploadModal = () => {
    if (!uploadModalDraft.trim()) return;
    setHrDetails(uploadModalDraft);
    setUploadModalOpen(false);
    setUploadModalDraft('');
  };

  const reviewerChrome = usesReviewerWorkspaceChrome(user);

  const summaryExtra = [
    ...(meta?.requested_by
      ? [{ label: 'Requested by', value: esc(meta.requested_by), tag: SOURCE_BADGE_ASSIGNMENT }]
      : []),
    ...(assignedHr
      ? [{ label: 'Assigned HR SPOC', value: esc(assignedHr), tag: SOURCE_BADGE_ASSIGNMENT }]
      : []),
    ...(hasRequestContext ? [{ label: 'Request status', value: esc(String(requestStatus)) }] : []),
  ];

  return (
    <OpportunityDetailShell
      reviewerChrome={reviewerChrome}
      pageTitle="Employee Cost Request"
      c={c}
      v={v}
      headerMode="hr_request"
      ariaLabel="Employee cost request"
      onBack={onBack}
      onClose={onClose}
      onHistory={() => document.getElementById('hr-hist')?.scrollIntoView({ block: 'start' })}
      caseStatusLabel={
        hasRequestContext ? String(requestStatus) : mode === 'live' ? 'No active request' : previewState.statusLabel
      }
      kpiStrip={
        <>
          <RoleKpiMetric label="Case reference" value={caseUserLabel(c, mode)} />
          <RoleKpiMetric label="Requested Employees" value={String(summary.requested_employees)} />
          <RoleKpiMetric label="Details Provided" value={String(summary.details_provided)} />
          <RoleKpiMetric label="Pending Details" value={String(summary.pending_details)} />
          <span className="sp" />
        </>
      }
      readOnlyBanner={
        !canEdit ? 'No active employee cost request is assigned to you for this opportunity.' : null
      }
      footerStatus={
        canEdit
          ? `Request status: ${requestStatus}`
          : 'Read-only — no employee cost request assigned to you.'
      }
      footerActions={
        <>
          <button type="button" className="btn sm" disabled={!canEdit || hrBusy} onClick={openUploadModal}>
            Upload Details
          </button>
          <button type="button" className="btn sm" disabled={!canEdit || hrBusy} onClick={() => void onSaveDraft()}>
            Save Draft
          </button>
          <button
            type="button"
            className="btn p"
            disabled={!canEdit || hrBusy}
            onClick={() => {
              if (!hrDetails.trim()) {
                toast?.('Enter HR details using Upload Details before submitting');
                return;
              }
              setSubmitConfirmOpen(true);
              setHrActionError(null);
            }}
          >
            Submit Details
          </button>
        </>
      }
    >
      {loadErr ? <p className="note er">{esc(loadErr)}</p> : null}
      {hrActionError ? <p className="note er">{esc(hrActionError)}</p> : null}

      <RoleCaseSummary c={c} v={v} user={user} mode={mode} variant="hr" extra={summaryExtra} />

      <WorkflowStatusTracker
        steps={[
          {
            key: 'raised',
            label: 'Request raised',
            done: hasRequestContext,
            current: false,
          },
          {
            key: 'assigned',
            label: assignedHr ? `Assigned · ${assignedHr}` : 'Assigned HR SPOC',
            done: hasRequestContext && Boolean(assignedHr),
            current: hasRequestContext && summary.pending_details > 0 && !canEdit,
          },
          {
            key: 'provided',
            label: 'Details provided',
            done: summary.details_provided > 0 && summary.pending_details === 0,
            current: hasRequestContext && summary.details_provided > 0 && summary.pending_details > 0,
          },
        ]}
      />

      <CollapsibleSection title="Request Details" id="hr-req-details" iconKey="hr" hideLeadingIcon={reviewerChrome} defaultOpen={false}>
        <p className="mut">
          {previewState.requestDetails ||
            (meta ? 'Review the employee cost lines and resource requirements below.' : 'No request metadata until a cost request is assigned.')}
        </p>
      </CollapsibleSection>

      <CollapsibleSection title="Employee Cost Request" id="hr-employees" iconKey="hr" hideLeadingIcon={reviewerChrome} defaultOpen={false}>
        <EmployeeTable
          rows={mode === 'live' ? employees : previewState.rows}
          canEdit={canEdit}
          onChange={setEmployees}
        />
      </CollapsibleSection>

      <CollapsibleSection title="Onshore Resource Requirements" id="hr-on" iconKey="eff" hideLeadingIcon={reviewerChrome} defaultOpen={false}>
        <ResourceTable work={v} side="on" region={c.region ?? undefined} reviewerChrome={reviewerChrome} />
      </CollapsibleSection>

      <CollapsibleSection title="Offshore Resource Requirements" id="hr-off" iconKey="eff" hideLeadingIcon={reviewerChrome} defaultOpen={false}>
        <ResourceTable work={v} side="off" region={c.region ?? undefined} reviewerChrome={reviewerChrome} />
      </CollapsibleSection>

      <section className="sec role-opp-hr-details-sec">
        <div className="cardh">
          <b>HR details summary</b>
        </div>
        {hrDetails.trim() ? (
          <pre className="in2 role-opp-hr-details-readonly">{hrDetails}</pre>
        ) : (
          <p className="mut">No HR details entered yet. Use Upload Details to add the required information.</p>
        )}
      </section>

      <CollapsibleSection title="Previous Requests & History" id="hr-hist" iconKey="hist" hideLeadingIcon={reviewerChrome} defaultOpen={false}>
        {mode === 'live' && api?.history?.length ? (
          <ul className="role-opp-version-list">
            {api.history.map((h) => (
              <li key={String(h.request_id)}>
                {esc(String(h.status))} · {esc(String(h.updated_at ?? h.submitted_at ?? ''))}
              </li>
            ))}
          </ul>
        ) : (
          <p className="mut">No prior requests recorded.</p>
        )}
      </CollapsibleSection>

      <WorkflowActionModal
        open={uploadModalOpen}
        title="Upload HR Details"
        ariaLabel="Upload HR Details"
        onClose={cancelUploadModal}
        footer={
          <>
            <button type="button" className="btn" onClick={cancelUploadModal}>
              Cancel
            </button>
            <button
              type="button"
              className="btn p"
              disabled={!uploadModalDraft.trim()}
              onClick={saveUploadModal}
            >
              Save Details
            </button>
          </>
        }
      >
        <p className="mut">Enter the required HR details below.</p>
        <label className="pt-workflow-field">
          <span className="pt-workflow-field-label">HR Details</span>
          <textarea
            className="in2 pt-workflow-textarea"
            rows={5}
            aria-label="HR Details"
            value={uploadModalDraft}
            onChange={(e) => setUploadModalDraft(e.target.value)}
          />
        </label>
      </WorkflowActionModal>

      <WorkflowActionModal
        open={submitConfirmOpen}
        title="Submit HR Details"
        onClose={() => {
          if (hrBusy) return;
          setSubmitConfirmOpen(false);
        }}
        footer={
          <>
            <button type="button" className="btn" disabled={hrBusy} onClick={() => setSubmitConfirmOpen(false)}>
              Cancel
            </button>
            <button type="button" className="btn p" disabled={hrBusy} onClick={() => void onSubmitConfirmed()}>
              {hrBusy ? 'Submitting…' : 'Confirm Submission'}
            </button>
          </>
        }
      >
        <p>Submit the entered HR details for this employee cost request? This will notify the requester and advance the HR workflow.</p>
      </WorkflowActionModal>
    </OpportunityDetailShell>
  );
}

function buildPreviewHrState(c: PricingCase, v: Version, user: DemoUser) {
  const requests = c.hrRequests ?? [];
  const mine = requests.find(
    (q) =>
      (q.assignedTo === user.name || (!q.assignedTo && user.name === 'HR SPOC 1')) &&
      q.status !== 'Validated' &&
      q.version === v.n,
  );
  const rows: EmployeeRow[] = mine
    ? [
        {
          line_id: mine.id,
          employee_ref: `${mine.role} / ${mine.experience}`,
          designation: mine.role,
          delivery_side: mine.side,
          requested_information: 'Cost and rate',
          annual_ctc: null,
          cost_per_hr: mine.responses[user.name]?.cost ?? null,
          response_status: mine.responses[user.name] ? 'Provided' : 'Pending',
        },
      ]
    : [];
  const canEdit = Boolean(mine && user.cls === 'hr');
  const providedCount = rows.filter((r) => r.response_status === 'Provided').length;
  return {
    canEdit,
    rows,
    assigned: Boolean(mine),
    requestedCount: mine ? 1 : 0,
    providedCount,
    pendingCount: mine ? Math.max(0, 1 - providedCount) : 0,
    statusLabel: mine ? mine.status : 'No active request',
    requestDetails: mine
      ? `${mine.role} · ${mine.experience} · ${mine.location} (V${mine.version})`
      : null,
    meta: mine
      ? {
          proposal_number: c.prop,
          requested_by: mine.by,
          assigned_hr_spoc: mine.assignedTo ?? user.name,
        }
      : null,
    savePreview: (db: AppDatabase, rows: EmployeeRow[], note: string, persist: () => void) => {
      if (!mine) return;
      const cost = rows[0]?.cost_per_hr;
      if (cost != null) submitHrPrice(db, mine.id, user.name, cost, null, note || 'Draft save', persist);
    },
    submitPreview: (db: AppDatabase, rows: EmployeeRow[], note: string, persist: () => void) => {
      if (!mine) return;
      const cost = rows[0]?.cost_per_hr;
      if (cost == null || !note.trim()) return;
      submitHrPrice(db, mine.id, user.name, cost, null, note, persist);
      mine.status = 'Submitted';
      persist();
    },
  };
}

function EmployeeTable({
  rows,
  canEdit,
  onChange,
}: {
  rows: EmployeeRow[];
  canEdit: boolean;
  onChange: (rows: EmployeeRow[]) => void;
}) {
  if (!rows.length) return <p className="mut">No employee lines on this request.</p>;
  return (
    <table className="tw">
      <thead>
        <tr>
          <th>Employee / role</th>
          <th>Designation</th>
          <th>Side</th>
          <th>Annual CTC</th>
          <th>Cost $/hr</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row, i) => (
          <tr key={row.line_id ?? i}>
            <td>{esc(row.employee_ref ?? '')}</td>
            <td>{esc(row.designation ?? '')}</td>
            <td>{esc(row.delivery_side ?? '')}</td>
            <td>
              <input
                type="number"
                className="in"
                disabled={!canEdit}
                value={row.annual_ctc ?? ''}
                onChange={(e) => {
                  const next = [...rows];
                  next[i] = { ...row, annual_ctc: e.target.value === '' ? null : Number(e.target.value) };
                  onChange(next);
                }}
              />
            </td>
            <td>
              <input
                type="number"
                className="in"
                disabled={!canEdit}
                value={row.cost_per_hr ?? ''}
                onChange={(e) => {
                  const next = [...rows];
                  next[i] = {
                    ...row,
                    cost_per_hr: e.target.value === '' ? null : Number(e.target.value),
                    response_status: e.target.value ? 'Partial' : row.response_status,
                  };
                  onChange(next);
                }}
              />
            </td>
            <td>{esc(row.response_status ?? 'Pending')}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function ResourceTable({
  work,
  side,
  region,
  reviewerChrome,
}: {
  work: Version;
  side: 'on' | 'off';
  region?: string;
  reviewerChrome: boolean;
}) {
  const rows = side === 'on' ? work.on : work.off;
  if (!rows.length) return <p className="mut">No {side === 'on' ? 'onshore' : 'offshore'} requirements.</p>;
  return (
    <table className={`tw${reviewerChrome ? ' role-opp-resource-table' : ''}`}>
      <thead>
        <tr>
          <th className="col-role">Role</th>
          <th>Experience</th>
          <th className="col-location">Location</th>
          <th>People</th>
          <th>Months</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.id}>
            <td className="col-role">{esc(r.roleLabel || r.role)}</td>
            <td>{esc(r.exp)}</td>
            <td className="col-location">{esc(r.location || region || '')}</td>
            <td className="r">{r.ppl}</td>
            <td className="r">{r.mo}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { calcRow, totals, versionSig } from '../../domain/calc';
import { additionalCostsPending } from '../../domain/odc';
import { clone, esc, fT, money, newRowId, pc } from '../../domain/format';
import { displayMoney, displayPcFraction } from '../../live/liveDisplay';
import { resolveLiveWorkspaceFinancialDisplay } from '../../live/liveWorkspaceFinancialDisplay';
import {
  activeStep,
  canEditCase,
  canEditLiveAdditionalCosts,
  canSaveLiveWorkspace,
  liveEditBlockReason,
  canViewClientCard,
  costOk,
  canEditLiveRateFields,
  latest,
  activeWorkingVersionNumber,
  myStep,
  revOk,
  stCls,
} from '../../domain/permissions';
import { workSig } from '../../domain/scenario';
import { submitPreviewHtml, valueApprovalPlan } from '../../domain/valueApproval';
import { resolveApprovedQuoteForView } from '../../live/liveApprovedQuote';
import {
  mergeChronologicalHistory,
  rowsFromApprovalDetails,
  rowsFromApprovedVersions,
  rowsFromCaseEvents,
} from '../../live/liveCaseHistory';
import type { ResourceRow } from '../../domain/types';
import type { VersionApprovalDetail } from '../../live/liveApprovalByVersion';
import type { ApprovedQuotesPayload } from '../../live/liveApprovedQuote';
import { runCaseChecks } from '../../domain/caseChecks';
import { mergeLiveSubmitBlockers, versionPendingApproval } from '../../live/liveSubmitBlockers';
import { needsExplicitReworkRevision } from '../../live/liveReworkDraft';
import { buildCaseCsv } from '../../domain/caseExport';
import { isRenewal, compareResourceVersions } from '../../domain/deckHelpers';
import { applyLivePriceMasterOnEdit, applyMasterDefaultsOnEdit } from '../../live/liveMasterDefaults';
import { applyDemoRateFieldChange } from '../../live/liveRateInput';
import { liveWorkspaceSaveBlockedReason } from '../../live/liveWorkspaceSave';
import { liveBenchAssumptionDirty, liveResourcesDirty } from '../../live/liveWorkspaceDomains';
import { resourceBaselineUnset, resourceWorkSig } from '../../live/liveResourceBaseline';
import { LiveEffortPricingPanel } from '../../live/LiveEffortPricingPanel';
import { totalsWithRenewalCola } from '../../domain/renewalCola';
import { TYPES, TBC } from '../../domain/constants';
import { useOpenCase, usePreview } from '../../preview/PreviewContext';
import {
  addResourceRow,
  decide,
  negotiateOffer,
  openCaseWork,
  recordColaNote,
  requestHrPrice,
  reviseCase,
  saveAdditionalCosts,
  colaWaiverDecision,
  saveDraft,
  submitCase,
  switchCaseVersion,
  findCase,
  validateHrCosts,
  validateHrPrice,
  viewVersion,
} from '../../preview/previewActions';
import { ResourceTable } from './ResourceTable';
import { AdditionalCosts } from './AdditionalCosts';
import { ScenarioFlyout } from './ScenarioFlyout';
import { CaseSummaryGrid } from './CaseSummaryGrid';
import { ClientRateCardModal } from './ClientRateCardModal';
import { HrWorkflowPanel } from './HrWorkflowPanel';
import { InlineHrPrice } from './InlineHrPrice';
import { FinancialSummary } from './FinancialSummary';
import { RenewalWorkspace } from './RenewalWorkspace';
import { valueRoleLabel } from '../../domain/valueApproval';
import { isPersistedResourceId } from '../../live/liveResourcePayload';
import { patchResourceRowField } from '../../domain/resourceFieldEdit';
import { resolveHoursPerMonth } from '../../domain/resourceUtilization';
import { caseUserLabel } from '../../domain/caseDisplay';
import { resolveDedicatedOpportunityView } from '../opportunity/resolveRoleOpportunityView';
import { shouldSuppressStandaloneReviewerComments } from '../../live/roleStandaloneCommentsPolicy';
import { RoleOpportunityRouter } from '../opportunity/RoleOpportunityRouter';
import { canCollapseFinancialSummary } from '../opportunity/roleWorkspaceUi';
import {
  afterLiveResourceFieldEdit,
  liveResourceRowAfterInsert,
  type LiveResourceCostEditContext,
} from '../../live/liveResourceCostEdit';

export function CaseOverlay() {
  const {
    ui,
    setUi,
    user,
    db,
    setDb,
    toast,
    closeCase,
    deckBack,
    ask,
    mode,
    liveActions,
    liveCaseBundle,
    liveCaseLoading,
    liveCaseHydrateError,
    liveSessionUserId,
    livePersonaEpoch,
  } = usePreview();
  const csRef = useRef<HTMLDivElement>(null);
  const [additionalSaving, setAdditionalSaving] = useState(false);
  const open = useOpenCase();

  useEffect(() => {
    if (!open || !ui.work) return;
    const el = csRef.current;
    if (!el) return;
    if (ui.open?.an) {
      const target = document.getElementById(ui.open.an);
      target?.scrollIntoView({ block: 'center' });
      setUi({ open: { ...ui.open, an: undefined } });
      return;
    }
    if (ui.caseScrollAnchor) el.scrollTop = ui.caseScrollAnchor;
  }, [open, ui.work, ui.open?.id, ui.open?.v, ui.open?.an, ui.caseScrollAnchor, setUi, ui.open]);

  const stagedFinancialSig =
    mode === 'live' && ui.work
      ? `${ui.persistedResourceSig ?? ''}|${resourceWorkSig(ui.work)}|${JSON.stringify(ui.work.odc)}`
      : ui.work
        ? workSig(ui.work)
        : '';
  useEffect(() => {
    if (mode !== 'live' || !ui.work || !ui.open?.id || !liveActions?.reconcileStagedFinancial) return;
    const liveCase = findCase(db, ui.open.id);
    if (!liveCase || ui.open.v !== latest(liveCase).n) return;
    if (additionalSaving) return;
    const timer = window.setTimeout(() => {
      void liveActions.reconcileStagedFinancial?.(ui.work!);
    }, 450);
    return () => window.clearTimeout(timer);
  }, [mode, ui.open?.id, ui.open?.v, stagedFinancialSig, liveActions, ui.work, additionalSaving, db]);

  const applyLiveCostRow = useCallback(
    (side: 'Onshore' | 'Offshore', rowId: string, update: (row: ResourceRow) => ResourceRow) => {
      setUi((prev) => {
        if (!prev.work || !prev.open) return prev;
        const work = { ...prev.work, on: [...prev.work.on], off: [...prev.work.off] };
        const arr = side === 'Onshore' ? work.on : work.off;
        const index = arr.findIndex((r) => r.id === rowId);
        if (index < 0) return prev;
        arr[index] = update({ ...arr[index] });
        const dirty =
          mode === 'live'
            ? liveResourcesDirty(work, prev.persistedResourceSig) ||
              liveBenchAssumptionDirty(work, prev.persistedBenchSig)
            : prev.dirty;
        return { ...prev, work, dirty };
      });
    },
    [mode, setUi],
  );

  const liveCostEditCtx = useMemo((): LiveResourceCostEditContext | null => {
    if (mode !== 'live' || !ui.open?.id) return null;
    return {
      mode,
      caseId: ui.open.id,
      personaEpoch: livePersonaEpoch ?? 0,
      applyRow: applyLiveCostRow,
    };
  }, [mode, ui.open?.id, livePersonaEpoch, applyLiveCostRow]);

  if (!ui.open || !open) return null;

  const dedicatedView =
    mode === 'live'
      ? resolveDedicatedOpportunityView(user, mode, open.case, liveCaseBundle ?? null, liveSessionUserId ?? null)
      : null;

  if (dedicatedView === 'employee_cost_request' || dedicatedView === 'pricing_approval_review') {
    return (
      <div id="ov" className="on" role="dialog" aria-modal="true" aria-label="Opportunity detail">
        <RoleOpportunityRouter />
      </div>
    );
  }

  if (!ui.work) {
    if (mode === 'live' && liveCaseLoading) {
      return (
        <div id="ov" className="on" role="dialog" aria-modal="true" aria-busy="true" aria-label="Loading pricing case">
          <div className="win">
            <div className="note i" style={{ margin: 24 }}>
              Loading case and resources from FastAPI…
            </div>
          </div>
        </div>
      );
    }
    if (mode === 'live' && ui.open && liveCaseHydrateError) {
      return (
        <div id="ov" className="on" role="dialog" aria-modal="true" aria-label="Case load failed">
          <div className="win">
            <div className="note e" style={{ margin: 24 }} role="alert">
              Could not load Working Draft resources: {liveCaseHydrateError}
            </div>
            <div style={{ margin: '0 24px 24px', display: 'flex', gap: 8 }}>
              {liveActions?.reloadOpenCase ? (
                <button type="button" className="btn p" onClick={() => void liveActions.reloadOpenCase()}>
                  Retry load
                </button>
              ) : null}
              <button type="button" className="btn" onClick={closeCase}>
                Close
              </button>
            </div>
          </div>
        </div>
      );
    }
    return null;
  }

  const { case: c, version: v } = open;
  const workingN = mode === 'live' ? activeWorkingVersionNumber(c, liveCaseBundle) : latest(c).n;
  const viewingHistorical = mode === 'live' && ui.open.v !== workingN;
  const displayWork = viewingHistorical && ui.historicalVersionWork ? ui.historicalVersionWork : ui.work!;
  const editable =
    !viewingHistorical && canEditCase(c, user, ui.open.v, mode, liveCaseBundle);
  const rateFieldsEditable = canEditLiveRateFields(c, user, ui.open.v, mode, liveCaseBundle);
  const additionalEditable =
    !viewingHistorical && canEditLiveAdditionalCosts(c, user, workingN, db, mode, liveCaseBundle);
  const workspaceSavable =
    mode === 'live' ? canSaveLiveWorkspace(c, user, ui.open.v, db, liveCaseBundle) : editable;
  const hist = viewingHistorical || v.n !== latest(c).n;
  const approvedQuoteDisplay =
    mode === 'live'
      ? resolveApprovedQuoteForView(
          c,
          ui.open.v,
          ui.historicalVersionFinancial,
          liveCaseBundle?.approvedQuotes as ApprovedQuotesPayload | null | undefined,
        )
      : typeof c.quote === 'number'
        ? c.quote
        : null;
  const workspaceHoursPerMonth =
    mode === 'live' ? (liveCaseBundle?.hoursPerMonth ?? resolveHoursPerMonth(null)) : undefined;
  const resourceTableHoursPerMonth = viewingHistorical
    ? (ui.historicalVersionHoursPerMonth ?? displayWork.capturedHoursPerMonth ?? null)
    : workspaceHoursPerMonth;
  const workspaceCalcOptions =
    mode === 'live' ? { hoursPerMonth: resourceTableHoursPerMonth ?? resolveHoursPerMonth(null) } : undefined;
  const t = isRenewal(c)
    ? totalsWithRenewalCola(c, v, displayWork, db)
    : totals(
        displayWork.on,
        displayWork.off,
        displayWork.bench,
        displayWork.odc,
        displayWork.legacyODC,
        displayWork.legacyAdditionalCost,
        db,
        workspaceCalcOptions,
      );
  const liveFinancialDisplay = resolveLiveWorkspaceFinancialDisplay({
    mode,
    user,
    db,
    apiFinancial: viewingHistorical
      ? ui.historicalVersionFinancial
      : (liveCaseBundle?.financial ?? null),
    viewingHistorical,
  });
  const staged = viewingHistorical ? displayWork.odc : (ui.additionalDraft ?? ui.work.odc);
  const additionalPending = viewingHistorical
    ? false
    : additionalCostsPending(ui.work.odc, staged);
  const resourcesDirtyLive =
    mode === 'live' ? liveResourcesDirty(ui.work, ui.persistedResourceSig) : ui.dirty;
  const benchDirtyLive =
    mode === 'live' ? liveBenchAssumptionDirty(ui.work, ui.persistedBenchSig) : false;
  const resourceBaselineMissing =
    mode === 'live' && !viewingHistorical && resourceBaselineUnset(ui.work, ui.persistedResourceSig);

  const markResourceWork = (work: NonNullable<typeof ui.work>) => {
    if (mode === 'live') {
      setUi((prev) => ({
        work,
        dirty:
          liveResourcesDirty(work, prev.persistedResourceSig) ||
          liveBenchAssumptionDirty(work, prev.persistedBenchSig),
      }));
      return;
    }
    const saved = latest(c);
    setUi({ work, dirty: workSig(work) !== versionSig({ ...saved, odc: work.odc }) });
  };

  const editRow = (side: 'Onshore' | 'Offshore', index: number, field: string, value: string) => {
    const work = { ...ui.work!, on: [...ui.work!.on], off: [...ui.work!.off] };
    const arr = side === 'Onshore' ? work.on : work.off;
    let row = { ...arr[index] };
    if (field.startsWith('demoRate:')) {
      const kind = field.split(':')[1] as 'cost' | 'price';
      row = { ...row, ...applyDemoRateFieldChange(row, kind, value, mode) };
    } else {
      row = patchResourceRowField(row, field, value, workspaceHoursPerMonth ?? resolveHoursPerMonth(null));
    }
    if (mode === 'live') {
      let liveRow = row;
      if (liveCostEditCtx && (field === 'cat' || field === 'role' || field === 'exp')) {
        liveRow = afterLiveResourceFieldEdit(liveCostEditCtx, side, index, field, row);
        liveRow = applyLivePriceMasterOnEdit(side, liveRow, field, db);
      }
      arr[index] = liveRow;
    } else {
      arr[index] = applyMasterDefaultsOnEdit(side, row, field, db);
    }
    markResourceWork(work);
  };

  const persist = () => setDb((d) => ({ ...d }));

  const handleValidateHrPriceRequest = async (requestId: string) => {
    const q = c.hrRequests?.find((x) => x.id === requestId);
    if (!q) return;
    const names = Object.keys(q.responses).filter((n) => q.responses[n]);
    if (!names.length) {
      toast('No HR responses to validate');
      return;
    }
    const selected = await ask(
      'Validate HR price',
      'Select the named response to use. Conflicting responses are never averaged.',
      [
        { label: 'Cancel', value: 'cancel' },
        ...names.map((n) => ({
          label: `${n}${costOk(user, db, mode) ? ` · $${q.responses[n]!.cost}/hr cost` : ''}`,
          value: n,
        })),
      ],
    );
    if (selected === 'cancel' || !q.responses[selected]) return;
    const err = validateHrPrice(db, ui, requestId, selected, () => setDb((d) => d), user.name);
    if (err) toast(err);
    else {
      const fresh = findCase(db, c.id);
      if (fresh && ui.open) {
        const lv = latest(fresh);
        setUi({ work: openCaseWork(fresh, lv), dirty: false, open: { ...ui.open, v: lv.n } });
      }
      toast('HR price validated (Preview Only)');
    }
  };

  const handleValidateLegacyHr = async () => {
    if (!c.hr?.assigned.every((n) => c.hr?.resp[n])) return;
    const selected = await ask(
      'Validate HR / MNH response',
      'Choose the response to validate. Conflicting costs are never silently averaged. Finance margin is a separate approved input.',
      [
        { label: 'Cancel', value: 'cancel' },
        ...c.hr.assigned.map((n) => ({
          label: `${n}${costOk(user, db, mode) && c.hr?.resp[n] ? ` · $${c.hr.resp[n]!.rate}/hr` : ''}`,
          value: n,
        })),
      ],
    );
    if (selected === 'cancel') return;
    const err = validateHrCosts(db, ui, () => setDb((d) => d), user.name, selected);
    if (err) toast(err);
    else toast('HR response validated (Preview Only)');
  };
  const workingVersion = latest(c);
  const actionVersion =
    mode === 'live' && (workingVersion.state === 'Draft' || workingVersion.state === 'Working Draft')
      ? workingVersion
      : v;
  const masterColaPctForChecks =
    db.cola?.find((row) => row.region === c.region)?.pct ?? null;
  const renewalReviewForChecks: import('../../live/liveRenewalReviewState').RenewalReviewApi | null | undefined =
    mode !== 'live'
      ? null
      : liveCaseBundle == null
        ? undefined
        : ((liveCaseBundle.renewalReview as import('../../live/liveRenewalReviewState').RenewalReviewApi | null) ??
          null);
  const caseChecks = runCaseChecks(
    c,
    actionVersion,
    displayWork,
    resourcesDirtyLive,
    db,
    mode === 'live',
    renewalReviewForChecks,
    mode === 'live' ? benchDirtyLive : false,
    masterColaPctForChecks,
  );
  const blockers =
    mode === 'live' && liveCaseBundle
      ? mergeLiveSubmitBlockers(caseChecks, liveCaseBundle, c, actionVersion)
      : caseChecks.filter((x) => !x[0]);
  const submitPendingReview = mode === 'live' && versionPendingApproval(liveCaseBundle, actionVersion.n);
  const reworkRevisionNeeded = mode === 'live' ? needsExplicitReworkRevision(liveCaseBundle, c) : { required: false as const };
  const longestMo = Math.max(0, ...displayWork.on.concat(displayWork.off).map((r) => +r.mo || 0));

  const removeRow = async (side: 'Onshore' | 'Offshore', index: number) => {
    const arr = side === 'Onshore' ? ui.work!.on : ui.work!.off;
    const row = clone(arr[index]);
    if (mode === 'live' && liveActions && isPersistedResourceId(row.id)) {
      const ok = await ask(
        'Remove resource',
        `Remove ${side} row ${index + 1} from the working draft? This cannot be undone after the server confirms deletion.`,
        [
          { label: 'Cancel', value: 'n' },
          { label: 'Remove', value: 'y', className: 'd' },
        ],
      );
      if (ok !== 'y') return;
      try {
        await liveActions.deleteResourceRow(row.id);
        toast('Resource removed');
      } catch {
        /* error surfaced by liveActions */
      }
      return;
    }
    const work = {
      ...ui.work!,
      on: side === 'Onshore' ? ui.work!.on.filter((_, j) => j !== index) : [...ui.work!.on],
      off: side === 'Offshore' ? ui.work!.off.filter((_, j) => j !== index) : [...ui.work!.off],
    };
    markResourceWork(work);
    if (mode !== 'live') {
      const undoPayload = { side, index, row };
      setUi((prev) => ({ ...prev, undoRow: undoPayload }));
      toast('Row removed', {
        label: 'Undo',
        onClick: () => {
          setUi((prev) => {
            const base = prev.work;
            if (!base) return {};
            const restore = { ...base, on: [...base.on], off: [...base.off] };
            const list = undoPayload.side === 'Onshore' ? restore.on : restore.off;
            list.splice(undoPayload.index, 0, undoPayload.row);
            return { work: restore, undoRow: null, dirty: true };
          });
          toast('Row restored (Preview Only)');
        },
      });
    }
  };

  const openSimulation = () => {
    const anchor = csRef.current?.scrollTop ?? 0;
    setUi({ scenarioOpen: { caseId: c.id, scroll: anchor }, caseScrollAnchor: anchor });
  };

  const handleSubmit = async () => {
    const workspaceBlocked =
      mode === 'live'
        ? resourcesDirtyLive || additionalPending || benchDirtyLive
        : ui.dirty;
    if (workspaceBlocked || blockers.length) return;
    if (mode === 'live' && liveActions) {
      await liveActions.submitForApproval();
      return;
    }
    const plan = valueApprovalPlan(c, v);
    if (!plan.roles.length) {
      toast(plan.text);
      return;
    }
    if (
      (await ask('Submit pricing version', submitPreviewHtml(c, v), [
        { label: 'Cancel', value: 'n' },
        { label: 'Submit', value: 'y', className: 'p' },
      ])) !== 'y'
    )
      return;
    const err = submitCase(db, ui, persist);
    if (err) toast(err);
    else {
      setUi({ dirty: false });
      toast('Submitted (Preview Only)');
    }
  };

  const switchVersion = async (nextV: number) => {
    if (mode === 'live' && liveActions) {
      const workingN = activeWorkingVersionNumber(c, liveCaseBundle);
      const working = c.vs.find((x) => x.n === workingN) ?? latest(c);
      if (ui.open && nextV === ui.open.v) return;
      if (nextV === workingN) {
        if (ui.liveWorkingStash) {
          setUi({
            work: ui.liveWorkingStash.work,
            persistedResourceSig: ui.liveWorkingStash.persistedResourceSig,
            persistedBenchSig: ui.liveWorkingStash.persistedBenchSig,
            additionalDraft: ui.liveWorkingStash.additionalDraft,
            liveWorkingStash: null,
            historicalVersionWork: null,
            historicalVersionHoursPerMonth: null,
            historicalVersionFinancial: null,
            open: { ...ui.open!, v: workingN },
          });
        } else {
          setUi({
            historicalVersionWork: null,
            historicalVersionHoursPerMonth: null,
            historicalVersionFinancial: null,
            open: { ...ui.open!, v: workingN },
          });
        }
        return;
      }
      if (nextV !== workingN || v.n !== nextV) {
        setUi({
          historicalVersionWork: null,
          historicalVersionHoursPerMonth: null,
          historicalVersionFinancial: null,
          open: { ...ui.open!, v: nextV },
        });
        const nextVer = c.vs.find((x) => x.n === nextV);
        if (
          nextV < workingN ||
          !nextVer ||
          (nextVer.state !== 'Draft' && nextVer.state !== 'Working Draft' && nextVer.state !== 'Provisional')
        ) {
          await liveActions.loadHistoricalVersion(nextV);
        }
        await liveActions.syncVersionApproval(nextV);
        return;
      }
      return;
    }
    if (ui.dirty) {
      const choice = await ask('Unsaved changes', 'Save the current draft before viewing another version?', [
        { label: 'Keep editing', value: 'k' },
        { label: 'Discard changes', value: 'd' },
        { label: 'Save draft', value: 's', className: 'p' },
      ]);
      if (choice === 'k') return;
      if (choice === 's') {
        saveDraft(db, ui, setUi, persist);
        toast('Draft saved (Preview Only)');
      }
    }
    switchCaseVersion(db, ui, nextV, setUi);
  };

  const approvalNotice = (
    <div className="cm-approval-notice">
      <span className="lb">Required approvals · opportunity value + GM</span>
      <b>{mode === 'live' ? 'Loaded from FastAPI readiness (writes blocked)' : revOk(user, db, mode) ? valueApprovalPlan(c, v).text : 'Restricted'}</b>
      <small>
        {mode === 'live'
          ? ((liveCaseBundle?.approvalReadiness as { blockers?: string[] } | null)?.blockers ?? [])
              .length
            ? `Backend blockers: ${((liveCaseBundle?.approvalReadiness as { blockers?: string[] } | null)?.blockers ?? ['Unavailable']).slice(0, 2).join(' · ')}`
            : 'Server governance routing (governance 9003)'
          : (
            <>
              Value {money(c.src)}
              {costOk(user, db, mode) ? ` · GM ${pc(v.gm)}` : ''}
            </>
          )}
      </small>
      {c.route?.ver === v.n ? <small>{esc(c.status)}</small> : null}
    </div>
  );

  return (
    <div id="ov" className="on" role="dialog" aria-modal="true" aria-label="Manage pricing case">
      <div className={`win${ui.overlayExpanded ? ' expanded' : ''}`}>
        <div className="wh">
          <button
            type="button"
            className="btn deck-back"
            disabled={!ui.navStack.length && !ui.open}
            title={ui.navStack.length ? 'Return to previous screen' : 'You are on the starting dashboard'}
            onClick={() => (ui.navStack.length ? deckBack() : closeCase())}
          >
            ← Back
          </button>
          <div>
            <h2>Manage Pricing · {esc(c.opp)}</h2>
            <div className="s">
              {c.prop} · {esc(c.acc)} · Version V{v.n}
            </div>
          </div>
          <span className={`bd ${stCls(c.status)}`} title="Business status">
            Case: {c.status}
          </span>
          <span
            className={`bd ${v.state === 'Draft' ? 'wa' : v.state === 'Approved' ? 'ok' : v.state === 'Returned' ? 'er' : 'pu'}`}
            title="Version status"
          >
            V{v.n}: {hist ? `Historical — ${v.state}` : v.state}
          </span>
          <span className="bd mu">Tech COE: {esc(c.est)}</span>
          <span className="sp" style={{ flex: 1 }} />
          <label className="mut" htmlFor="vsel">
            Version
          </label>
          <select
            id="vsel"
            className="in"
            aria-label="Pricing case version"
            value={v.n}
            onChange={(e) => void switchVersion(Number(e.target.value))}
          >
            {c.vs.map((ver) => {
              const isCurrentDraft =
                ver.n === workingN &&
                (ver.state === 'Draft' || ver.state === 'Working Draft' || ver.state === 'Provisional');
              const role = isCurrentDraft ? 'current draft' : 'historical';
              return (
                <option key={ver.n} value={ver.n}>
                  V{ver.n} — {role} ({ver.state})
                </option>
              );
            })}
          </select>
          <button
            type="button"
            className="btn"
            data-a="editversion"
            disabled={
              !(user.cls === 'est' && c.est === user.name && v.n === workingN) ||
              (mode === 'live' && viewingHistorical)
            }
            title="Edit current draft; submitted versions require a revised draft"
            onClick={() => {
              void (async () => {
                if (mode === 'live' && liveActions) {
                  if (v.state === 'Draft') {
                    document.getElementById('sec-eff')?.scrollIntoView({ block: 'start' });
                    toast('Current draft is ready to edit.');
                    return;
                  }
                  const ok = await ask(
                    `Edit version V${v.n}`,
                    `V${v.n} has been returned. Editing creates draft V${v.n + 1}. The saved version and its approval decisions remain unchanged.`,
                    [
                      { label: 'Cancel', value: 'n' },
                      { label: 'Create editable draft', value: 'y', className: 'p' },
                    ],
                  );
                  if (ok !== 'y') return;
                  await liveActions.createPricingRevision(v.n);
                  return;
                }
                if (v.state === 'Draft') {
                  document.getElementById('sec-eff')?.scrollIntoView({ block: 'start' });
                  return;
                }
                if (v.state !== 'Draft' && v.n === latest(c).n) {
                  reviseCase(db, ui, persist, user.name);
                  toast('Revised draft created (Preview Only)');
                }
              })();
            }}
          >
            {v.state === 'Draft' ? `Edit V${v.n}` : `Edit / revise V${v.n}`}
          </button>
          {mode === 'live' &&
          user.cls === 'est' &&
          c.est === user.name &&
          v.n === workingN &&
          v.state === 'Returned' &&
          reworkRevisionNeeded.required ? (
            <button
              type="button"
              className="btn p sm"
              onClick={async () => {
                const ok = await ask(
                  `Create revised draft V${v.n + 1}`,
                  `V${v.n} has been returned. Editing creates draft V${v.n + 1}. The saved version and its approval decisions remain unchanged.`,
                  [
                    { label: 'Cancel', value: 'n' },
                    { label: 'Create editable draft', value: 'y', className: 'p' },
                  ],
                );
                if (ok !== 'y') return;
                await liveActions?.createPricingRevision(v.n);
              }}
            >
              Create revised draft V{v.n + 1}
            </button>
          ) : null}
          {user.cls !== 'hr' && (
            <button
              type="button"
              className="btn"
              title={`Export curated CSV${costOk(user, db, mode) ? '' : ' (cost fields omitted)'}`}
              onClick={() => {
                const exportV =
                  viewingHistorical && ui.historicalVersionWork
                    ? { ...v, on: displayWork.on, off: displayWork.off, odc: displayWork.odc }
                    : v;
                setUi({ csvPreview: buildCaseCsv(c, exportV, user, db) });
              }}
            >
              Export
            </button>
          )}
          <button
            type="button"
            className="btn"
            onClick={() => document.getElementById('sec-rev')?.scrollIntoView({ block: 'center' })}
          >
            History
          </button>
          <button type="button" className="btn" aria-label="Close" onClick={() => closeCase()}>
            ✕ Close
          </button>
        </div>
        <div className="mini-metrics">
          <div>
            <small>Case reference</small>
            <b>{caseUserLabel(c, mode)}</b>
          </div>
          <div>
            <small>People · role requirements</small>
            <b>{t.people}</b>
          </div>
          <div>
            <small>Longest role duration</small>
            <b>{longestMo} months</b>
          </div>
          <div>
            <small>Calculated revenue</small>
            <b>
              {revOk(user, db, mode)
                ? liveFinancialDisplay
                  ? liveFinancialDisplay.revenueLabel
                  : t.rev == null
                    ? 'Not calculated'
                    : displayMoney(t.rev, mode)
                : 'Restricted'}
            </b>
          </div>
          <div>
            <small>Contribution margin</small>
            <b>
              {costOk(user, db, mode)
                ? liveFinancialDisplay
                  ? liveFinancialDisplay.cmLabel
                  : displayPcFraction(t.cm, mode)
                : 'Restricted'}
            </b>
          </div>
          <span className="sp" />
          {approvalNotice}
          {user.cls !== 'hr' && (
            <button
              type="button"
              className="btn sm simulation-launch top-simulation"
              title="Open Simulation"
              aria-label="Open Simulation"
              onClick={openSimulation}
            >
              <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <rect x="3" y="4" width="7" height="7" rx="1.5" />
                <rect x="14" y="4" width="7" height="7" rx="1.5" />
                <path d="M5 17h14m-4-3 4 3-4 3" />
              </svg>
              <span>Simulation</span>
            </button>
          )}
        </div>
        <div className={`wb${ui.checksCollapsed ? ' checks-folded' : ''}`}>
          <div
            id="cs"
            ref={csRef}
            onScroll={() => setUi({ caseScrollAnchor: csRef.current?.scrollTop ?? 0 })}
          >
            {hist && (
              <div className="note hist" style={{ marginBottom: 10 }}>
                <b>Historical version V{v.n}</b> — read-only snapshot. Current version is V{latest(c).n}. History is never overwritten.
              </div>
            )}
            <CaseSummaryGrid c={c} v={v} />
            <section className="sec" id="sec-eff">
              <div className="cardh">
                <b>Effort & Pricing</b>
              </div>
              {user.cls === 'hr' ? (
                <div className="note i" style={{ margin: '10px 0' }}>
                  <b>HR SPOC workspace</b> — view role requirements below. Supply missing costs and row-level pricing in{' '}
                  <button type="button" className="btn sm" onClick={() => document.getElementById('sec-rev')?.scrollIntoView({ block: 'center' })}>
                    Review & History
                  </button>
                  . Commercial fields remain restricted.
                </div>
              ) : mode === 'live' ? (
                <LiveEffortPricingPanel
                  c={c}
                  v={v}
                  user={user}
                  db={db}
                  work={displayWork}
                  editable={editable}
                  uiUid={user.id}
                  persist={persist}
                  onColaNote={() => toast('COLA review notes require the approved renewal workflow API.')}
                  onColaToast={toast}
                  renewalApi={liveCaseBundle?.renewalReview ?? null}
                  onRenewalRefresh={liveActions?.reloadOpenCase}
                />
              ) : (
                <RatePathPanel
                  c={c}
                  v={v}
                  user={user}
                  db={db}
                  uiUid={ui.uid}
                  work={ui.work}
                  editable={editable}
                  persist={persist}
                  onCola={() => {
                    recordColaNote(db, ui, () => setDb((d) => d), user.name);
                    toast('COLA note recorded (Preview Only)');
                  }}
                  onColaToast={toast}
                  onClientCard={() => canViewClientCard(user.id) && c.clientRateCard && setUi({ clientCardId: c.id })}
                  onHrRequest={(side, idx) => {
                    const err = requestHrPrice(db, ui, side, idx, persist, user.name);
                    if (err) toast(err);
                    else toast('HR price requested (Preview Only)');
                  }}
                  onColaDraftVersion={(caseId, versionN) => {
                    if (ui.open?.id !== caseId) return;
                    const fresh = findCase(db, caseId);
                    const nv = fresh?.vs.find((x) => x.n === versionN);
                    if (fresh && nv) setUi({ open: { ...ui.open, v: versionN }, work: openCaseWork(fresh, nv), dirty: false });
                  }}
                  onHrValidate={(requestId) => void handleValidateHrPriceRequest(requestId)}
                />
              )}
              <div id="tb-Onshore">
                <ResourceTable
                  side="Onshore"
                  rows={displayWork.on}
                  work={displayWork}
                  mode={mode}
                  editable={user.cls !== 'hr' && editable}
                  liveEstimationDropdowns={mode === 'live'}
                  liveRoleText={false}
                  resourceLoadError={mode === 'live' ? liveCaseHydrateError : null}
                  onRetryLoad={mode === 'live' && liveActions ? () => void liveActions.reloadOpenCase() : undefined}
                  user={user}
                  db={db}
                  demoRateEd={canEditLiveRateFields(c, user, ui.open!.v, mode, liveCaseBundle)}
                  onChange={editRow}
                  onAdd={() => markResourceWork(addResourceRow(ui.work!, 'Onshore'))}
                  onDup={(i) => {
                    const work = { ...ui.work!, on: [...ui.work!.on] };
                    const ins = i + 1;
                    const dupRow = liveResourceRowAfterInsert(liveCostEditCtx, 'Onshore', ins, {
                      ...clone(work.on[i]),
                      id: newRowId(),
                    });
                    work.on.splice(ins, 0, dupRow);
                    markResourceWork(work);
                  }}
                  onDel={(i) => void removeRow('Onshore', i)}
                  hoursPerMonth={resourceTableHoursPerMonth}
                />
              </div>
              <div id="tb-Offshore">
                <ResourceTable
                  side="Offshore"
                  rows={displayWork.off}
                  work={displayWork}
                  mode={mode}
                  editable={user.cls !== 'hr' && editable}
                  liveEstimationDropdowns={mode === 'live'}
                  liveRoleText={false}
                  resourceLoadError={mode === 'live' ? liveCaseHydrateError : null}
                  onRetryLoad={mode === 'live' && liveActions ? () => void liveActions.reloadOpenCase() : undefined}
                  user={user}
                  db={db}
                  demoRateEd={canEditLiveRateFields(c, user, ui.open!.v, mode, liveCaseBundle)}
                  onChange={editRow}
                  onAdd={() => markResourceWork(addResourceRow(ui.work!, 'Offshore'))}
                  onDup={(i) => {
                    const work = { ...ui.work!, off: [...ui.work!.off] };
                    const ins = i + 1;
                    const dupRow = liveResourceRowAfterInsert(liveCostEditCtx, 'Offshore', ins, {
                      ...clone(work.off[i]),
                      id: newRowId(),
                    });
                    work.off.splice(ins, 0, dupRow);
                    markResourceWork(work);
                  }}
                  onDel={(i) => void removeRow('Offshore', i)}
                  hoursPerMonth={resourceTableHoursPerMonth}
                />
              </div>
              {user.cls !== 'hr' && (
                <div id="tb-ODC">
                  <AdditionalCosts
                    rows={viewingHistorical ? displayWork.odc : ui.work.odc}
                    staged={staged}
                    editable={additionalEditable}
                    expanded={ui.additionalExpanded}
                    pending={additionalPending}
                    user={user}
                    db={db}
                    onToggle={() => setUi({ additionalExpanded: !ui.additionalExpanded })}
                    onField={(index, key, value) => {
                      const draft = clone(staged);
                      (draft[index] as Record<string, string>)[key] = value;
                      setUi({ additionalDraft: draft });
                    }}
                    mode={mode}
                    saving={additionalSaving}
                    onSave={() => {
                      if (mode === 'live') {
                        if (!liveActions) {
                          toast('Live workspace still loading — reload the case if this persists');
                          return;
                        }
                        if (additionalSaving) return;
                        setAdditionalSaving(true);
                        void liveActions
                          .saveAdditionalCosts(staged)
                          .finally(() => setAdditionalSaving(false));
                        return;
                      }
                      const err = saveAdditionalCosts(db, { ...ui, additionalDraft: staged }, setUi, persist);
                      if (err) toast(err);
                      else toast('Additional Costs Saved (Preview Only)');
                    }}
                  />
                </div>
              )}
            </section>
            <section
              className={`sec financial-summary-sec${
                canCollapseFinancialSummary(user) && ui.financialSummaryCollapsed ? ' is-collapsed' : ''
              }`}
              id="sec-fin"
            >
              <div className="cardh financial-summary-cardh">
                <b>Financial Summary</b>
                <span className="bd wa">
                  {mode === 'live' ? 'FastAPI provisional financial-summary' : 'Demonstration calculation — not Finance-approved'}
                </span>
                {canCollapseFinancialSummary(user) ? (
                  <>
                    <span className="sp" style={{ flex: 1 }} />
                    <div className="summary-heading-tools">
                      <button
                        type="button"
                        className="btn sm"
                        aria-expanded={!ui.financialSummaryCollapsed}
                        aria-controls="fs"
                        onClick={() => setUi({ financialSummaryCollapsed: !ui.financialSummaryCollapsed })}
                      >
                        {ui.financialSummaryCollapsed ? 'Expand details' : 'Collapse details'}
                      </button>
                    </div>
                  </>
                ) : null}
              </div>
              {(!canCollapseFinancialSummary(user) || !ui.financialSummaryCollapsed) && (
                <div className="in2" id="fs">
                  {user.cls === 'hr' ? (
                    <span className="mut">Not available for your role.</span>
                  ) : (
                    <FinancialSummary
                      c={c}
                      v={v}
                      work={displayWork}
                      user={user}
                      db={db}
                      mode={mode}
                      apiFinancial={
                        viewingHistorical
                          ? ui.historicalVersionFinancial
                          : (liveCaseBundle?.financial ?? null)
                      }
                      savedFinancial={liveCaseBundle?.savedFinancial ?? null}
                      draftSavedAt={liveCaseBundle?.draftSavedAt ?? null}
                      editable={editable}
                      onBench={(bench) => markResourceWork({ ...ui.work!, bench: Number(bench) })}
                      approvedQuote={approvedQuoteDisplay}
                      viewingHistorical={viewingHistorical}
                    />
                  )}
                </div>
              )}
            </section>
            {ui.csvPreview && (
              <section className="sec">
                <div className="cardh">
                  <b>CSV export preview</b>
                  <button type="button" className="btn sm" onClick={() => setUi({ csvPreview: null })}>
                    Close
                  </button>
                </div>
                <pre className="in2" style={{ whiteSpace: 'pre-wrap', fontSize: 11, maxHeight: 240, overflow: 'auto' }}>
                  {ui.csvPreview}
                </pre>
              </section>
            )}
            <ReviewSection
              c={c}
              v={v}
              user={user}
              db={db}
              ui={ui}
              mode={mode}
              viewingHistorical={viewingHistorical}
              caseEvents={(liveCaseBundle?.caseEvents as { event_type?: string; occurred_at?: string; actor_display_name?: string; details_json?: string }[] | null) ?? null}
              approvalDetailsByVersion={
                (liveCaseBundle?.approvalDetailsByVersion as Record<number, VersionApprovalDetail | null>) ?? null
              }
              approvedQuotes={liveCaseBundle?.approvedQuotes as import('../../live/liveApprovedQuote').ApprovedQuotesPayload | null}
              setUi={setUi}
              persist={persist}
              onValidateHrPrice={(id) => void handleValidateHrPriceRequest(id)}
              onValidateLegacyHr={() => void handleValidateLegacyHr()}
              onRevise={() => {
                reviseCase(db, ui, persist, user.name);
                toast('Revised draft created (Preview Only)');
              }}
              onDecide={(d, reason) => {
                if (mode === 'live') {
                  void liveActions?.recordApprovalDecision(d, reason);
                  return;
                }
                if (decide(db, ui, d, reason, persist)) toast('Decision recorded (Preview Only)');
                else toast('Reason required to return');
              }}
              onNegotiate={(note, discount) => {
                const err = negotiateOffer(db, ui, note, discount, user.name, setUi, persist);
                if (err) {
                  toast(err);
                  return err;
                }
                toast('Negotiated offer recorded (Preview Only)');
                return null;
              }}
            />
          </div>
          <aside className="rr" id="rr">
            <ChecksRail
              c={c}
              v={actionVersion}
              work={displayWork}
              user={user}
              db={db}
              dirty={resourcesDirtyLive}
              financialAssumptionsDirty={benchDirtyLive}
              liveMode={mode === 'live'}
              renewalReview={renewalReviewForChecks}
              masterColaPct={masterColaPctForChecks}
              collapsed={ui.checksCollapsed}
              onToggle={() => setUi({ checksCollapsed: !ui.checksCollapsed })}
            />
          </aside>
        </div>
        <div className="ab" id="ab">
          <span className="subtitle" style={{ maxWidth: '42%' }}>
            {blockers.length
              ? `Complete the highlighted checks before submit — ${blockers[0][1]}`
              : editable
                ? mode === 'live'
                  ? 'Ready to submit (server enforces blockers)'
                  : 'Ready to submit (Preview Only)'
                : ''}
          </span>
          <ActionBar
            c={c}
            v={actionVersion}
            user={user}
            ui={ui}
            mode={mode}
            editable={editable}
            workspaceSavable={workspaceSavable || (reworkRevisionNeeded.required && resourcesDirtyLive)}
            rateFieldsEditable={rateFieldsEditable}
            liveCaseBundle={liveCaseBundle}
            openVersion={ui.open.v}
            blockers={blockers}
            submitPendingReview={submitPendingReview}
            reworkRevisionNeeded={reworkRevisionNeeded}
            additionalPending={additionalPending}
            resourcesDirty={resourcesDirtyLive}
            benchDirty={benchDirtyLive}
            resourceBaselineMissing={resourceBaselineMissing}
            onCreateRevision={() => {
              if (mode === 'live' && liveActions && reworkRevisionNeeded.required) {
                void liveActions.createPricingRevision(reworkRevisionNeeded.sourceVersion);
              }
            }}
            onSaveWorkspace={() => {
              if (mode === 'live' && liveActions && ui.work) {
                void liveActions.saveWorkspaceDraft(ui.work, {
                  includeAdditionalCosts: additionalPending && additionalEditable,
                });
              }
            }}
            onSave={() => {
              if (mode === 'live' && liveActions) {
                void liveActions.saveDraft();
                return;
              }
              saveDraft(db, ui, setUi, persist);
              toast('Draft saved (Preview Only)');
            }}
            onSubmit={() => void handleSubmit()}
            onClose={closeCase}
            onDecide={(d, reason) => {
              if (decide(db, ui, d, reason, persist)) toast('Decision recorded (Preview Only)');
              else toast('Reason required to return');
            }}
            onRevise={() => {
              reviseCase(db, ui, persist, user.name);
              toast('Revised draft created (Preview Only)');
            }}
            onColaWaiver={(d) => {
              const err = colaWaiverDecision(db, ui, d, user.name, persist);
              if (err) toast(err);
              else toast(`BU Head ${d.toLowerCase()} no-COLA request (Preview Only)`);
            }}
          />
        </div>
        {ui.scenarioOpen?.caseId === c.id && (
          <ScenarioFlyout
            onBack={() => {
              const scroll = ui.scenarioOpen?.scroll ?? ui.caseScrollAnchor;
              setUi({ scenarioOpen: null, caseScrollAnchor: scroll });
            }}
          />
        )}
      </div>
    </div>
  );
}

function RatePathPanel({
  c,
  v,
  user,
  db,
  uiUid,
  work,
  editable,
  persist,
  onCola,
  onColaToast,
  onClientCard,
  onHrRequest,
  onHrValidate,
  onColaDraftVersion,
}: {
  c: import('../../domain/types').PricingCase;
  v: import('../../domain/types').Version;
  user: import('../../domain/types').DemoUser;
  db: import('../../domain/types').AppDatabase;
  uiUid: string;
  work: NonNullable<import('../../domain/types').UiState['work']>;
  editable: boolean;
  persist: () => void;
  onCola: () => void;
  onColaToast: (msg: string) => void;
  onClientCard: () => void;
  onHrRequest: (side: 'Onshore' | 'Offshore', index: number) => void;
  onHrValidate: (requestId: string) => void;
  onColaDraftVersion?: (caseId: string, versionN: number) => void;
}) {
  if (isRenewal(c)) {
    return (
        <RenewalWorkspace
        c={c}
        v={v}
        user={user}
        db={db}
        work={work}
        editable={editable}
        uiUid={uiUid}
        persist={persist}
        onColaNote={onCola}
        onToast={onColaToast}
        onColaDraftVersion={onColaDraftVersion}
      />
    );
  }
  if (c.oppType !== TYPES[1] && c.oppType !== TYPES[2]) {
    const rows = [...work.on, ...work.off];
    if (!rows.length) return null;
    return (
      <div className="path-panel">
        <h3>{esc(c.oppType || '')}</h3>
        <p>No rate available → exception, never invented. Level bands {TBC}</p>
        <div className="tw">
          <table>
            <thead>
              <tr>
                <th>Skill</th>
                <th>Level</th>
                <th>Location</th>
                <th>Qty</th>
                <th>Months</th>
                <th>Rate source</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={r.id + i}>
                  <td>{esc(r.role)}</td>
                  <td>{esc(r.exp)}</td>
                  <td>{esc(r.location || c.region)}</td>
                  <td>{r.ppl}</td>
                  <td>{r.mo}</td>
                  <td>
                    <span className={`bd ${r.source === 'Client rate' ? 'ok' : r.source === 'HR cost' ? 'wa' : 'pu'}`}>
                      {r.source || 'C5i standard'}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }
  if (user.cls === 'hr') return null;
  return (
    <div className="path-panel">
      <div className="reference-panel-heading">
        <h3>{esc(c.oppType || '')}</h3>
        {c.oppType === TYPES[1] ? (
          <button
            type="button"
            className={`bd client-card-badge ${c.clientRateCard ? 'ok' : 'er'}`}
            disabled={!canViewClientCard(user.id) || !c.clientRateCard}
            title={
              !c.clientRateCard
                ? 'Client rate card is unavailable'
                : canViewClientCard(user.id)
                  ? 'View client rate-card requirements'
                  : 'Only EVP and Admin can open this reference'
            }
            onClick={onClientCard}
          >
            Client rate card · {c.clientRateCard ? 'Available' : 'Unavailable'}
          </button>
        ) : null}
      </div>
      <div className="tw">
        <table className="skill-requirements">
          <thead>
            <tr>
              <th>Skill</th>
              <th>Experience</th>
              <th>Location</th>
              <th>Qty</th>
              <th>Months</th>
            </tr>
          </thead>
          <tbody>
            {([
              ['Onshore', work.on],
              ['Offshore', work.off],
            ] as const).flatMap(([side, rows]) =>
              rows.map((r, i) => (
                <tr key={side + r.id + i}>
                  <td>{esc(r.roleLabel || r.role)}</td>
                  <td>{esc(r.exp)}</td>
                  <td>{esc(r.location || c.region)}</td>
                  <td>{r.ppl}</td>
                  <td>
                    <div className="months-row-action">
                      <span>{r.mo}</span>
                      <div className="inline-price-action">
                        <InlineHrPrice
                          c={c}
                          v={v}
                          r={r}
                          side={side}
                          user={user}
                          db={db}
                          editable={editable}
                          onRequest={() => onHrRequest(side, i)}
                          onValidate={onHrValidate}
                        />
                      </div>
                    </div>
                  </td>
                </tr>
              )),
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function ReviewSection({
  c,
  v,
  user,
  db,
  ui,
  mode,
  viewingHistorical = false,
  caseEvents = null,
  approvalDetailsByVersion = null,
  approvedQuotes = null,
  setUi,
  persist,
  onValidateHrPrice,
  onValidateLegacyHr,
  onRevise,
  onDecide,
  onNegotiate,
}: {
  c: import('../../domain/types').PricingCase;
  v: import('../../domain/types').Version;
  user: import('../../domain/types').DemoUser;
  db: import('../../domain/types').AppDatabase;
  ui: import('../../domain/types').UiState;
  mode: import('../../context/AppDataContext').AppDataMode;
  viewingHistorical?: boolean;
  caseEvents?: { event_type?: string; occurred_at?: string; actor_display_name?: string; details_json?: string }[] | null;
  approvalDetailsByVersion?: Record<number, VersionApprovalDetail | null> | null;
  approvedQuotes?: import('../../live/liveApprovedQuote').ApprovedQuotesPayload | null;
  setUi: (p: Partial<import('../../domain/types').UiState>) => void;
  persist: () => void;
  onValidateHrPrice: (requestId: string) => void;
  onValidateLegacyHr: () => void;
  onRevise: () => void;
  onDecide: (d: 'Approved' | 'Returned', reason: string) => void;
  onNegotiate: (note: string, discount: number) => string | null;
}) {
  const [negNote, setNegNote] = useState('');
  const [negDiscount, setNegDiscount] = useState('');
  const canNeg = (user.cls === 'est' && c.est === user.name) || (user.cls === 'cp' && c.cp === user.name);
  const step = viewingHistorical || (mode === 'live' && v.state === 'Returned') ? null : myStep(c, user);
  const cur = v.n === latest(c).n && !viewingHistorical;
  const cmpFrom = Number(ui.noteOpen?.split('|')[0] || c.vs[0]?.n || 1);
  const cmpTo = Number(ui.noteOpen?.split('|')[1] || latest(c).n);
  const va = c.vs.find((x) => x.n === cmpFrom);
  const vb = c.vs.find((x) => x.n === cmpTo);
  const route = v.approvalSnapshot ?? (c.route && (!c.route.ver || c.route.ver === v.n) ? c.route : null);
  return (
    <section className="sec" id="sec-rev">
      <div className="cardh">
        <b>Review & History</b>
        <span className="mut">Versions: {c.vs.map((x) => 'V' + x.n + ' ' + x.state).join(' · ')}</span>
        {mode !== 'live' && user.cls === 'est' && c.est === user.name && cur && (
          <button type="button" className="btn sm" data-a="revise" onClick={onRevise}>
            Create revised draft
          </button>
        )}
      </div>
      <div className="in2">
        {route ? (
          <div className="approval-journey">
            <b>
              V{v.n} · approval status
            </b>
            {route.steps.map((x, i) => {
              const active = activeStep(c) === x;
              const status =
                x.dec?.d ||
                (active ? 'Awaiting decision' : cur ? 'Waiting for prior approval' : 'Not completed · historical version');
              const badge =
                x.dec?.d === 'Approved' ? 'ok' : x.dec?.d === 'Returned' ? 'er' : active ? 'pu' : 'mu';
              return (
                <div key={i} className="approval-journey-row">
                  <span className={`bd ${badge}`}>{status}</span>
                  <b>{valueRoleLabel(x.role)}</b>
                  <span>{esc(x.who)}</span>
                  {x.dec ? (
                    <small>
                      {fT(x.dec.ts)} · {esc(x.dec.reason)}
                    </small>
                  ) : null}
                </div>
              );
            })}
          </div>
        ) : (
          <div className="note">
            {mode === 'live' && v.state === 'Draft'
              ? 'This version has not been submitted for approval.'
              : 'This version has not been submitted for approval.'}
          </div>
        )}
        {shouldSuppressStandaloneReviewerComments(user, mode) ? null : (
          <HrWorkflowPanel
            c={c}
            v={v}
            user={user}
            db={db}
            persist={persist}
            onValidateRequest={onValidateHrPrice}
            onValidateLegacy={onValidateLegacyHr}
          />
        )}
        {canNeg && cur && (c.quote != null || c.status === 'Approved') ? (
          <details className="compact-help" style={{ marginBottom: 16 }}>
            <summary>Negotiation · new offer version</summary>
            <textarea id="neg-note" className="in" rows={2} placeholder="Offer note" value={negNote} onChange={(e) => setNegNote(e.target.value)} style={{ width: '100%', marginTop: 8 }} />
            <label className="mut" style={{ display: 'block', marginTop: 8 }}>
              Discount %
              <input id="neg-discount" className="in" type="number" min={0} max={99.99} step={0.01} value={negDiscount} onChange={(e) => setNegDiscount(e.target.value)} style={{ width: 100, marginLeft: 8 }} />
            </label>
            <button
              type="button"
              className="btn p sm"
              style={{ marginTop: 8 }}
              onClick={() => {
                const err = onNegotiate(negNote, Number(negDiscount));
                if (err) return;
                setNegNote('');
                setNegDiscount('');
              }}
            >
              Record negotiated offer
            </button>
            <p className="mut">Prior approvals cannot authorize the new version (Preview Only).</p>
          </details>
        ) : null}
        {c.vs.length > 1 && user.cls !== 'hr' && (
          <details className="compact-help" style={{ marginBottom: 16 }}>
            <summary>Compare resource changes between versions</summary>
            <div style={{ display: 'flex', gap: 8, margin: '12px 0', flexWrap: 'wrap' }}>
              <select
                className="in"
                aria-label="Compare from version"
                value={cmpFrom}
                onChange={(e) => setUi({ noteOpen: `${e.target.value}|${cmpTo}` })}
              >
                {c.vs.map((ver) => (
                  <option key={ver.n} value={ver.n}>
                    V{ver.n}
                  </option>
                ))}
              </select>
              <span>to</span>
              <select
                className="in"
                aria-label="Compare to version"
                value={cmpTo}
                onChange={(e) => setUi({ noteOpen: `${cmpFrom}|${e.target.value}` })}
              >
                {c.vs.map((ver) => (
                  <option key={ver.n} value={ver.n}>
                    V{ver.n}
                  </option>
                ))}
              </select>
            </div>
            <div id="cmpresult">
              {va && vb ? (
                compareResourceVersions(va, vb).length ? (
                  <ul>
                    {compareResourceVersions(va, vb).map((line) => (
                      <li key={line}>{line}</li>
                    ))}
                  </ul>
                ) : (
                  <span className="mut">No resource differences detected.</span>
                )
              ) : null}
            </div>
          </details>
        )}
        {step && cur && mode !== 'live' && (
          <div className="note i">
            <b>
              Your {valueRoleLabel(step.role)} decision · V{v.n}
            </b>
            <textarea
              id="reason"
              className="in"
              rows={2}
              placeholder="Comment; required when returning"
              aria-label="Decision reason"
              style={{ marginTop: 6, width: '100%' }}
            />
            <div className="review-buttons" style={{ marginTop: 6 }}>
              <button type="button" className="btn d" onClick={() => onDecide('Returned', (document.getElementById('reason') as HTMLTextAreaElement)?.value || '')}>
                Return for rework
              </button>{' '}
              <button type="button" className="btn g" onClick={() => onDecide('Approved', (document.getElementById('reason') as HTMLTextAreaElement)?.value || '')}>
                Approve
                {route?.steps.some((x) => !x.dec && x !== step) ? ' and send to next reviewer' : ''}
              </button>
            </div>
          </div>
        )}
        {activeStep(c) && cur && !step && (
          <div className="note">Awaiting {esc(activeStep(c)?.who || '')}. Only the assigned active reviewer can decide.</div>
        )}
        {viewingHistorical ? (
          <div className="note">Historical version V{v.n} — read-only snapshot. Current version is V{latest(c).n}.</div>
        ) : null}
        <div className="tl" style={{ marginTop: 8 }}>
          {mergeChronologicalHistory(
            rowsFromCaseEvents(caseEvents ?? [], {
              omitDecisionEvents: Boolean(
                approvalDetailsByVersion &&
                  Object.values(approvalDetailsByVersion).some((d) => (d?.decisions?.length ?? 0) > 0),
              ),
            }),
            [
              ...rowsFromApprovalDetails(approvalDetailsByVersion ?? {}),
              ...rowsFromApprovedVersions(c.vs, approvedQuotes ?? null, {
                skipWhenEventPersisted: Boolean(
                  (caseEvents ?? []).some((e) => e.event_type === 'ApprovedQuoteRecorded'),
                ),
              }),
            ],
          )
            .filter((e) =>
              user.cls !== 'hr'
                ? true
                : ['Created', 'HR request', 'HR response', 'HR price request', 'HR price response', 'HR validation'].includes(e.type),
            )
            .map((e, i) => (
            <div key={i} className="e">
              <b>{esc(e.type)}</b>{' '}
              <span className="mut">
                {esc(e.who)}
                {e.role ? ` · ${esc(e.role)}` : ''} · {fT(e.ts)}
                {e.v ? ` · ${esc(e.v)}` : ''}
              </span>
              <div>{esc(e.txt)}</div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

function ChecksRail({
  c,
  v,
  work,
  user,
  db,
  dirty,
  financialAssumptionsDirty,
  liveMode,
  renewalReview,
  masterColaPct,
  collapsed,
  onToggle,
}: {
  c: import('../../domain/types').PricingCase;
  v: import('../../domain/types').Version;
  work: NonNullable<import('../../domain/types').UiState['work']>;
  user: import('../../domain/types').DemoUser;
  db: import('../../domain/types').AppDatabase;
  dirty: boolean;
  financialAssumptionsDirty?: boolean;
  liveMode?: boolean;
  renewalReview?: import('../../live/liveRenewalReviewState').RenewalReviewApi | null | undefined;
  masterColaPct?: number | null;
  collapsed: boolean;
  onToggle: () => void;
}) {
  const checks = runCaseChecks(
    c,
    v,
    work,
    dirty,
    db,
    liveMode,
    renewalReview,
    financialAssumptionsDirty,
    masterColaPct,
  );
  const fails = checks.filter((x) => !x[0]).length;
  return (
    <section className={`rc compact-checks ${collapsed ? 'is-collapsed' : ''}`}>
      <div className="cardh">
        <b>Checks</b>
        <button
          type="button"
          className="btn sm"
          aria-expanded={!collapsed}
          aria-controls="checks-details"
          onClick={onToggle}
          title={collapsed ? 'Expand checks' : 'Collapse checks'}
        >
          {collapsed ? '＋' : '−'}
        </button>
      </div>
      {user.cls === 'hr' ? (
        <div className="in2">
          <span className="mut">Not applicable to your role.</span>
        </div>
      ) : (
        <>
          <div className="checks-overview" hidden={collapsed}>
            {fails ? `${fails} item(s) need attention` : 'All checks passed'}
            <span className="mut">{checks.length} check(s)</span>
          </div>
          <div id="checks-details" hidden={collapsed}>
            {checks.map(([ok, text], i) => (
              <div key={i} className="check-line">
                {ok ? (text.includes('Overall Contribution Margin is at or below 10%') ? '⚠' : '✓') : '•'} {text}
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

function ActionBar({
  c,
  v,
  user,
  ui,
  mode,
  editable,
  workspaceSavable,
  rateFieldsEditable,
  additionalPending,
  resourcesDirty,
  benchDirty = false,
  resourceBaselineMissing,
  liveCaseBundle,
  openVersion,
  blockers,
  submitPendingReview = false,
  onSaveWorkspace,
  onSave,
  onSubmit,
  onClose,
  onDecide,
  onRevise,
  onCreateRevision,
  onColaWaiver,
  reworkRevisionNeeded = { required: false },
}: {
  c: import('../../domain/types').PricingCase;
  v: import('../../domain/types').Version;
  user: import('../../domain/types').DemoUser;
  ui: import('../../domain/types').UiState;
  mode: import('../../context/AppDataContext').AppDataMode;
  editable: boolean;
  workspaceSavable: boolean;
  rateFieldsEditable: boolean;
  additionalPending: boolean;
  resourcesDirty: boolean;
  benchDirty?: boolean;
  resourceBaselineMissing: boolean;
  liveCaseBundle?: import('../../context/AppDataContext').LiveCaseBundle | null;
  openVersion: number;
  blockers: ReturnType<typeof runCaseChecks>;
  submitPendingReview?: boolean;
  reworkRevisionNeeded?: { required: true; sourceVersion: number } | { required: false };
  onSaveWorkspace: () => void;
  onSave: () => void;
  onSubmit: () => void;
  onClose: () => void;
  onDecide: (d: 'Approved' | 'Returned', reason: string) => void;
  onRevise: () => void;
  onCreateRevision?: () => void;
  onColaWaiver: (d: 'Approved' | 'Returned') => void;
}) {
  const step = myStep(c, user);
  const cur = v.n === latest(c).n;
  const nextReviewer = step && c.route?.steps.find((x, i) => !x.dec && x !== step && c.route!.steps.indexOf(x) > c.route!.steps.indexOf(step));

  if (isRenewal(c) && cur && v.renewal?.exception?.status === 'Pending' && user.name === c.bur) {
    return (
      <>
        <span>BU Head decision: no-COLA exception for V{v.n}</span>
        <span className="sp" style={{ flex: 1 }} />
        <button type="button" className="btn d" onClick={() => onColaWaiver('Returned')}>
          Return no-COLA request
        </button>
        <button type="button" className="btn g" onClick={() => onColaWaiver('Approved')}>
          Approve no COLA
        </button>
      </>
    );
  }

  if (editable || (mode === 'live' && (rateFieldsEditable || workspaceSavable))) {
    if (mode === 'live') {
      const fullDraftEditor = editable;
      const blockedReopen = liveWorkspaceSaveBlockedReason(liveCaseBundle?.draftStatus, {
        permitted: liveCaseBundle?.reopenPermitted,
        blockReason: liveCaseBundle?.reopenBlockReason,
      });
      const workspaceDirty = resourcesDirty || additionalPending || benchDirty;
      const dirtyTitle = workspaceDirty ? 'Save draft first' : 'Submit for approval';
      return (
        <>
          <span className="mut">
            {blockedReopen
              ? blockedReopen
              : resourcesDirty && additionalPending && benchDirty
                ? '● Unsaved resource changes, bench loading, and Additional Costs'
                : resourcesDirty && benchDirty
                  ? '● Unsaved resource changes and bench loading'
                  : benchDirty && additionalPending
                    ? '● Unsaved bench loading and Additional Costs'
                    : resourcesDirty && additionalPending
                      ? '● Unsaved resource changes and Additional Costs'
                      : benchDirty
                        ? '● Unsaved financial assumptions (bench loading)'
                        : resourcesDirty
                          ? '● Unsaved resource changes'
                          : additionalPending
                            ? '● Unsaved Additional Costs — section Save commits costs only; Save draft persists the full workspace'
                            : liveCaseBundle?.draftStatus === 'Locked' && liveCaseBundle?.reopenPermitted
                              ? 'Locked working draft — Save reopens it for revision when authorized'
                              : '✔ Workspace matches server'}
          </span>
          <span className="sp" style={{ flex: 1 }} />
          <button
            type="button"
            className="btn"
            disabled={!!blockedReopen || !workspaceDirty || !!resourceBaselineMissing}
            title={
              workspaceDirty
                ? benchDirty && !resourcesDirty && !additionalPending
                  ? 'Persist bench loading and capture working draft revision'
                  : 'Save Onshore/Offshore resources, bench loading, pending Additional Costs, and refresh financial context'
                : 'No unsaved workspace changes'
            }
            onClick={onSaveWorkspace}
          >
            Save draft
          </button>
          {fullDraftEditor ? (
            <>
              <button
                type="button"
                className="btn"
                disabled={workspaceDirty}
                title={workspaceDirty ? 'Save draft first — then capture working draft revision' : 'Capture working draft revision'}
                onClick={onSave}
              >
                Save draft revision
              </button>
              {submitPendingReview ? (
                <span className="mut scenario-submit-reason" role="status">
                  V{v.n} submitted — pending approval review (open Review &amp; History)
                </span>
              ) : (
                <>
                  <button
                    type="button"
                    className="btn p"
                    disabled={workspaceDirty || blockers.length > 0}
                    title={blockers[0]?.[1] || dirtyTitle}
                    onClick={onSubmit}
                  >
                    Submit for approval
                  </button>
                  {blockers.length > 0 && (
                    <span className="scenario-submit-reason" role="status">
                      Submit unavailable: {blockers[0][1]}
                      {blockers.length > 1 ? ` · ${blockers.length - 1} more check(s)` : ''}
                    </span>
                  )}
                </>
              )}
            </>
          ) : (
            <span className="mut">Hourly rate edits only — full resource edits require Tech COE or pricing:case:write</span>
          )}
        </>
      );
    }
    if (editable) {
      return (
        <>
          <span className="mut">{ui.dirty ? '● Unsaved changes' : '✔ Draft saved'}</span>
          <span className="sp" style={{ flex: 1 }} />
          <button type="button" className="btn" disabled={!ui.dirty} onClick={onSave}>
            Save draft
          </button>
          <button
            type="button"
            className="btn p"
            disabled={ui.dirty || blockers.length > 0}
            title={blockers[0]?.[1] || (ui.dirty ? 'Save draft first' : 'Submit for approval')}
            onClick={onSubmit}
          >
            Submit for approval
          </button>
          {blockers.length > 0 && (
            <span className="scenario-submit-reason" role="status">
              Submit unavailable: {blockers[0][1]}
              {blockers.length > 1 ? ` · ${blockers.length - 1} more check(s)` : ''}
            </span>
          )}
        </>
      );
    }
  }
  if (step && cur && mode !== 'live') {
    return (
      <>
        <span className="mut">You are the active {valueRoleLabel(step.role)} reviewer. Decide in Review & History below.</span>
        <span className="sp" style={{ flex: 1 }} />
        <button type="button" className="btn d" onClick={() => onDecide('Returned', (document.getElementById('reason') as HTMLTextAreaElement)?.value || '')}>
          Return for rework
        </button>
        <button type="button" className="btn g" onClick={() => onDecide('Approved', (document.getElementById('reason') as HTMLTextAreaElement)?.value || '')}>
          {nextReviewer ? 'Approve and send to next reviewer' : 'Approve'}
        </button>
      </>
    );
  }
  if (
    mode !== 'live' &&
    user.cls === 'est' &&
    c.est === user.name &&
    cur &&
    ['Approved', 'Rework Required', 'Revision Requested'].includes(c.status)
  ) {
    return (
      <>
        <span className="mut">Submitted snapshots are read-only. Revision creates a new draft under the same opportunity/proposal.</span>
        <span className="sp" style={{ flex: 1 }} />
        <button type="button" className="btn p" onClick={onRevise}>
          Create revised draft V{latest(c).n + 1}
        </button>
      </>
    );
  }
  if (
    mode === 'live' &&
    reworkRevisionNeeded.required &&
    user.cls === 'est' &&
    c.est === user.name &&
    cur
  ) {
    return (
      <>
        <span className="mut">
          {c.status === 'Rework Required' || c.status === 'Revision Requested'
            ? 'Returned for rework — create an editable revised draft, then save and submit.'
            : liveWorkspaceSaveBlockedReason(liveCaseBundle?.draftStatus, {
                permitted: liveCaseBundle?.reopenPermitted,
                blockReason: liveCaseBundle?.reopenBlockReason,
              })}
        </span>
        <span className="sp" style={{ flex: 1 }} />
        <button type="button" className="btn" onClick={onClose}>
          Close
        </button>
        <button type="button" className="btn p" onClick={() => onCreateRevision?.()}>
          Create revised draft V{reworkRevisionNeeded.sourceVersion + 1}
        </button>
      </>
    );
  }
  if (
    mode === 'live' &&
    liveCaseBundle?.draftStatus &&
    liveCaseBundle.draftStatus !== 'Editable' &&
    !workspaceSavable
  ) {
    return (
      <>
        <span className="mut">
          {liveWorkspaceSaveBlockedReason(liveCaseBundle.draftStatus, {
            permitted: liveCaseBundle.reopenPermitted,
            blockReason: liveCaseBundle.reopenBlockReason,
          })}
        </span>
        <span className="sp" style={{ flex: 1 }} />
        <button type="button" className="btn" onClick={onClose}>
          Close
        </button>
      </>
    );
  }
  if (
    mode === 'live' &&
    liveCaseBundle?.draftStatus === 'Editable' &&
    !editable &&
    !workspaceSavable &&
    !rateFieldsEditable &&
    cur
  ) {
    const target = activeWorkingVersionNumber(c, liveCaseBundle);
    return (
      <>
        <span className="mut">
          {target != null
            ? `Switch to V${target} (current working draft) to edit and submit.`
            : liveEditBlockReason(c, openVersion, liveCaseBundle)}
        </span>
        <span className="sp" style={{ flex: 1 }} />
        <button type="button" className="btn" onClick={onClose}>
          Close
        </button>
      </>
    );
  }
  const readOnlyMsg =
    mode === 'live'
      ? user.cls === 'hr' && !rateFieldsEditable
        ? 'HR SPOC: respond in Review & History. No commercial actions.'
        : liveEditBlockReason(c, openVersion, liveCaseBundle)
      : user.cls === 'hr'
        ? 'HR SPOC: respond in Review & History. No commercial actions.'
        : 'Read-only for your identity.';
  return (
    <>
      <span className="mut">{readOnlyMsg}</span>
      <span className="sp" style={{ flex: 1 }} />
      <button type="button" className="btn" onClick={onClose}>
        Close
      </button>
    </>
  );
}
import { useCallback, useEffect, useMemo, useRef } from 'react';
import { VALUE_POLICY } from '../../domain/constants';
import { esc, fT, money, pc } from '../../domain/format';
import { displayMoney, displayPcFraction } from '../../live/liveDisplay';
import {
  activeWorkingVersionNumber,
  canEditCase,
  canEditLiveRateFields,
  canEditSimulationStaging,
  costOk,
  demoRateEditable,
  latest,
  revOk,
} from '../../domain/permissions';
import { applyDemoRateFieldChange } from '../../live/liveRateInput';
import { applyLivePriceMasterOnEdit, applyMasterDefaultsOnEdit } from '../../live/liveMasterDefaults';
import {
  currentDraftScenarioResult,
  financialToResult,
  formatScenarioMetric,
} from '../../live/liveScenarioMappers';
import { displayScenarioLabel } from '../../live/liveScenarioNaming';
import {
  normalizeScenarioCompareSelection,
  scenarioCompareOptionValue,
} from '../../live/liveScenarioCompareKeys';
import { ScenarioFinancialNotice } from './ScenarioFinancialNotice';
import {
  ensureScenarioBase,
  makeScenario,
  scenarioFingerprint,
  scenarioResult,
  workFromScenarioInputs,
} from '../../domain/scenario';
import { useOpenCase, usePreview } from '../../preview/PreviewContext';
import {
  applyScenario,
  deleteScenarioAt,
  openCaseWork,
  saveScenario,
} from '../../preview/previewActions';
import type { AppDatabase, DemoUser, ResourceRow, ScenarioEntry, WorkCopy } from '../../domain/types';
import {
  afterLiveResourceFieldEdit,
  liveResourceRowAfterInsert,
  type LiveResourceCostEditContext,
} from '../../live/liveResourceCostEdit';
import { scenarioComparisonRows } from './scenarioUi';
import { liveScenarioComparisonRows } from './scenarioUi.live';
import { describeSnapshotFinancialUnavailable } from '../../live/liveScenarioFinancial';
import {
  scenarioSnapshotApplyReady,
  userFacingScenarioBlockers,
  userFacingScenarioWarnings,
} from '../../live/liveScenarioUserMessages';
import { ResourceTable } from './ResourceTable';
import { AdditionalCosts } from './AdditionalCosts';
import { clone, newRowId } from '../../domain/format';
import { addResourceRow } from '../../preview/previewActions';
import { patchResourceRowField } from '../../domain/resourceFieldEdit';
import { resolveHoursPerMonth } from '../../domain/resourceUtilization';
import { resourceWorkSig } from '../../live/liveResourceBaseline';
import { caseUserLabel } from '../../domain/caseDisplay';
import {
  LOW_OVERALL_CM_WARNING,
  liveFinancialWarningsForDisplay,
  overallCmLowWarning,
  resolveLiveOverallCmForWarning,
  resolveWorkspaceOverallCm,
} from '../../live/liveLowContributionMargin';
import { scenarioListingFromCatalog } from '../../live/liveScenarioCatalog';
import { logScenarioDiag, scenarioCatalogSummary } from '../../live/liveScenarioDiagnostics';

export function ScenarioFlyout({ onBack }: { onBack: () => void }) {
  const {
    db,
    ui,
    setUi,
    user,
    setDb,
    toast,
    ask,
    mode,
    liveActions,
    liveCaseBundle,
    liveScenarioCatalog,
    livePersonaEpoch,
  } = usePreview();
  const scenarioBusy = useRef(false);
  const open = useOpenCase();
  const c = open?.case;
  const v = open?.version;
  const simulatorOpen = Boolean(c && ui.scenarioOpen?.caseId === c.id);
  const compare = useMemo(() => {
    const hasBaseOption =
      mode === 'live'
        ? Boolean(v?.scenarioBase) && !v?.baseScenarioDeleted
        : !v?.baseScenarioDeleted;
    let state: { caseId: string; version: number; from: string; to: string };
    if (c && v && ui.scenarioCompare?.caseId === c.id && ui.scenarioCompare.version === v.n) {
      state = ui.scenarioCompare;
    } else if (c && v) {
      state = {
        caseId: c.id,
        version: v.n,
        from: hasBaseOption ? 'base' : 'current',
        to: 'current',
      };
    } else {
      return { caseId: '', version: 0, from: 'current', to: 'current' };
    }
    return v ? normalizeScenarioCompareSelection(state, v, hasBaseOption) : state;
  }, [
    c?.id,
    mode,
    v,
    ui.scenarioCompare?.caseId,
    ui.scenarioCompare?.version,
    ui.scenarioCompare?.from,
    ui.scenarioCompare?.to,
  ]);

  const scenarioRefreshRef = useRef<string | null>(null);

  useEffect(() => {
    if (!simulatorOpen || mode !== 'live' || !liveActions || !c) return;
    const token = c.id;
    if (scenarioRefreshRef.current === token) return;
    scenarioRefreshRef.current = token;
    void liveActions.refreshScenarios();
    if (ui.work && liveActions.reconcileStagedFinancial) {
      void liveActions.reconcileStagedFinancial(ui.work);
    }
  }, [c?.id, liveActions, mode, simulatorOpen, ui.work]);

  useEffect(() => {
    if (!simulatorOpen) {
      scenarioRefreshRef.current = null;
    }
  }, [simulatorOpen]);

  useEffect(() => {
    if (!simulatorOpen || mode !== 'live' || !liveActions || !c) return;
    void liveActions.compareScenariosApi(compare.from, compare.to);
  }, [c?.id, compare.from, compare.to, liveActions, mode, simulatorOpen]);

  const liveCatalog = mode === 'live' ? (liveScenarioCatalog ?? liveCaseBundle?.scenarios ?? null) : null;
  const liveListing = useMemo(
    () => (mode === 'live' ? scenarioListingFromCatalog(liveCatalog) : null),
    [mode, liveCatalog],
  );

  useEffect(() => {
    if (!simulatorOpen || mode !== 'live' || !c) return;
    logScenarioDiag('scenario_listing_render', {
      caseId: c.id,
      draftId: liveCaseBundle?.workingDraftId ?? null,
      selectedVersion: v?.n ?? ui.open?.v ?? null,
      logicalWorkingVersion: activeWorkingVersionNumber(c, liveCaseBundle),
      source: 'ScenarioFlyout',
      ...scenarioCatalogSummary(liveCatalog),
    });
  }, [simulatorOpen, mode, c, v?.n, ui.open?.v, liveCaseBundle, liveCatalog, liveListing?.saved.length]);

  const stagingShownIndex =
    ui.scenarioShown && ui.scenarioShown.caseId === c?.id && ui.scenarioShown.version === v?.n
      ? ui.scenarioShown.index
      : null;
  const stagingLiveWork =
    mode === 'live' && stagingShownIndex === -2 && ui.work ? (ui.scenarioStagingWork ?? ui.work) : null;
  const stagingFinancialSig = stagingLiveWork
    ? `${resourceWorkSig(stagingLiveWork)}|${JSON.stringify(stagingLiveWork.odc)}`
    : '';
  useEffect(() => {
    if (mode !== 'live' || stagingShownIndex !== -2 || !stagingLiveWork || !liveActions?.reconcileStagedFinancial) {
      return;
    }
    const timer = window.setTimeout(() => {
      void liveActions.reconcileStagedFinancial?.(stagingLiveWork);
    }, 450);
    return () => window.clearTimeout(timer);
  }, [mode, stagingShownIndex, stagingFinancialSig, liveActions, stagingLiveWork]);

  const work = ui.work;
  const workingN = useMemo(() => {
    if (!c) return 1;
    return mode === 'live' ? activeWorkingVersionNumber(c, liveCaseBundle) : latest(c).n;
  }, [c, mode, liveCaseBundle]);

  const scenarioShownIndex = useMemo(() => {
    if (!c || !v || !ui.scenarioShown) return null;
    if (ui.scenarioShown.caseId !== c.id || ui.scenarioShown.version !== v.n) return null;
    return ui.scenarioShown.index;
  }, [c, v, ui.scenarioShown]);

  const editingCurrentDraft = scenarioShownIndex === -2;

  const committedWork = useMemo((): WorkCopy | undefined => {
    if (!work || !c || !v) return work ?? undefined;
    if (mode !== 'live') return work;
    const workingVer = c.vs.find((x) => x.n === workingN) ?? c.vs[c.vs.length - 1];
    return workingVer ? openCaseWork(c, workingVer) : work;
  }, [work, c, v, mode, workingN]);

  const stagingWork = useMemo((): WorkCopy | undefined => {
    if (!work) return undefined;
    if (mode === 'live' && editingCurrentDraft) {
      return ui.scenarioStagingWork ?? committedWork ?? work;
    }
    return work;
  }, [work, mode, editingCurrentDraft, ui.scenarioStagingWork, committedWork]);

  const currentDraftResult = useMemo(() => {
    if (!c || !v || !work) return null;
    return mode === 'live'
      ? currentDraftScenarioResult(liveCaseBundle?.financial ?? null)
      : scenarioResult(c, v, work);
  }, [c, v, work, mode, liveCaseBundle?.financial]);

  const currentRowResult = useMemo(() => {
    if (mode === 'live') {
      const stagedActive = editingCurrentDraft && ui.scenarioStagingWork;
      if (stagedActive && liveCaseBundle?.financial) {
        const fromStaging = financialToResult(liveCaseBundle.financial as import('../../live/apiTypes').ApiFinancialPreview);
        if (fromStaging.cost != null || fromStaging.rev != null || fromStaging.cm != null) return fromStaging;
      }
      const enginePreview = liveCaseBundle?.scenarios?.currentDraftEnginePreview;
      if (enginePreview) {
        const fromEngine = financialToResult(enginePreview as import('../../live/apiTypes').ApiFinancialPreview);
        if (fromEngine.cost != null || fromEngine.rev != null || fromEngine.cm != null) return fromEngine;
      }
    }
    return currentDraftResult;
  }, [
    mode,
    editingCurrentDraft,
    ui.scenarioStagingWork,
    liveCaseBundle?.financial,
    liveCaseBundle?.scenarios?.currentDraftEnginePreview,
    currentDraftResult,
  ]);

  const draftFinancialWarnings = useMemo(() => {
    if (mode !== 'live' || !liveCaseBundle?.financial || !c || !v || !work || !stagingWork) return [];
    const raw = Array.isArray((liveCaseBundle.financial as { warnings?: unknown }).warnings)
      ? ((liveCaseBundle.financial as { warnings: string[] }).warnings ?? [])
      : [];
    const cmSource = editingCurrentDraft ? stagingWork : work;
    const cm = resolveLiveOverallCmForWarning(c, v, cmSource, db, liveCaseBundle?.financial ?? null);
    return userFacingScenarioWarnings(liveFinancialWarningsForDisplay(raw, cm));
  }, [mode, liveCaseBundle?.financial, c, v, editingCurrentDraft, stagingWork, work, db]);

  const applyStagingCostRow = useCallback(
    (side: 'Onshore' | 'Offshore', rowId: string, update: (row: ResourceRow) => ResourceRow) => {
      setUi((prev) => {
        if (!prev.work) return prev;
        const baseCommitted =
          mode === 'live' && c && v
            ? (() => {
                const wn = activeWorkingVersionNumber(c, liveCaseBundle);
                const wVer = c.vs.find((x) => x.n === wn) ?? c.vs[c.vs.length - 1];
                return wVer ? openCaseWork(c, wVer) : prev.work;
              })()
            : prev.work;
        const base = prev.scenarioStagingWork ?? clone(baseCommitted);
        const next = { ...base, on: [...base.on], off: [...base.off] };
        const arr = side === 'Onshore' ? next.on : next.off;
        const index = arr.findIndex((r) => r.id === rowId);
        if (index < 0) return prev;
        arr[index] = update({ ...arr[index] });
        return { ...prev, scenarioStagingWork: next };
      });
    },
    [c, v, mode, liveCaseBundle, setUi],
  );

  const liveStagingCostCtx = useMemo((): LiveResourceCostEditContext | null => {
    if (mode !== 'live' || !ui.open?.id || !editingCurrentDraft) return null;
    return {
      mode,
      caseId: ui.open.id,
      personaEpoch: livePersonaEpoch ?? 0,
      applyRow: applyStagingCostRow,
    };
  }, [mode, ui.open?.id, livePersonaEpoch, editingCurrentDraft, applyStagingCostRow]);

  if (!open || !ui.work || !c || !v) return null;
  const workReady = ui.work;
  const committedWorkResolved: WorkCopy = committedWork ?? workReady;
  const stagingWorkResolved: WorkCopy = stagingWork ?? workReady;
  const currentRowResultResolved = currentRowResult ?? currentDraftResult;
  const simV =
    mode === 'live' ? c.vs.find((x) => x.n === workingN) ?? v : v;
  const workingVer =
    mode === 'live' ? c.vs.find((x) => x.n === workingN) ?? c.vs[c.vs.length - 1] : latest(c);
  const simulationEditable =
    mode === 'live' ? canEditSimulationStaging(c, user, liveCaseBundle) : canEditCase(c, user, ui.open!.v, mode, liveCaseBundle);
  const editable = simulationEditable;
  const base =
    mode === 'live'
      ? liveListing?.base ??
        (simV.baseScenarioMissing || simV.baseScenarioDeleted ? null : (simV.scenarioBase ?? null))
      : v.baseScenarioDeleted
        ? null
        : ensureScenarioBase(c, v);
  const legacyBase =
    mode === 'live' ? (liveListing?.legacyBase ?? simV.scenarioLegacyBase ?? null) : null;
  const savedScenarios =
    mode === 'live' ? (liveListing?.saved ?? simV.scenarios ?? []) : simV.scenarios ?? [];
  const baseRowTitle = 'Base Scenario';
  const baseRowHint = 'Current valid baseline · read-only';
  const legacyRowTitle = 'Base Scenario (legacy snapshot)';
  const legacyRowHint = 'Legacy snapshot · read-only · cannot apply';
  const shown = scenarioShownIndex;
  const comparePayload = liveCaseBundle?.scenarios?.compare;
  const fpBasis = editingCurrentDraft && mode === 'live' ? stagingWorkResolved : workReady;
  const fpCurrent = scenarioFingerprint(makeScenario(c, v, fpBasis).inputs);
  const draftFinancialBlockers =
    mode === 'live' && liveCaseBundle?.financial
      ? (Array.isArray((liveCaseBundle.financial as { blockers?: unknown }).blockers)
          ? ((liveCaseBundle.financial as { blockers: string[] }).blockers ?? [])
          : [])
      : [];
  const scenarioLowCmWarning =
    mode === 'live' &&
    c &&
    v &&
    workReady &&
    overallCmLowWarning(
      resolveLiveOverallCmForWarning(
        c,
        v,
        editingCurrentDraft ? stagingWorkResolved : workReady,
        db,
        liveCaseBundle?.financial ?? null,
      ),
    );

  const scenarioHoursPerMonth =
    mode === 'live' ? liveCaseBundle?.hoursPerMonth : undefined;

  const editRow = (side: 'Onshore' | 'Offshore', index: number, field: string, value: string) => {
    if (mode === 'live' && !editingCurrentDraft) return;
    const base: WorkCopy =
      mode === 'live' ? (ui.scenarioStagingWork ?? clone(committedWorkResolved)) : workReady;
    const next: WorkCopy = { ...base, on: [...base.on], off: [...base.off] };
    const arr = side === 'Onshore' ? next.on : next.off;
    let row = { ...arr[index] } as (typeof arr)[0];
    if (field.startsWith('demoRate:')) {
      const kind = field.split(':')[1] as 'cost' | 'price';
      row = { ...row, ...applyDemoRateFieldChange(row, kind, value, mode) };
    } else {
      row = patchResourceRowField(row, field, value, scenarioHoursPerMonth ?? 160);
    }
    if (mode === 'live' && liveStagingCostCtx && (field === 'cat' || field === 'role' || field === 'exp')) {
      let liveRow = afterLiveResourceFieldEdit(liveStagingCostCtx, side, index, field, row);
      liveRow = applyLivePriceMasterOnEdit(side, liveRow, field, db);
      arr[index] = liveRow;
    } else if (mode !== 'live') {
      arr[index] = applyMasterDefaultsOnEdit(side, row, field, db);
    } else {
      arr[index] = row;
    }
    if (mode === 'live') setUi({ scenarioStagingWork: next });
    else setUi({ work: next, dirty: true });
  };

  const touchStagingResources = (next: WorkCopy) => {
    if (mode === 'live') setUi({ scenarioStagingWork: next });
    else setUi({ work: next, dirty: true });
  };

  const save = () => {
    if (mode === 'live' && liveActions) {
      if (!editingCurrentDraft) {
        toast('Open Current Draft to capture a new saved scenario');
        return;
      }
      if (scenarioBusy.current) return;
      scenarioBusy.current = true;
      void liveActions.saveScenarioCapture(stagingWorkResolved, committedWorkResolved).finally(() => {
        scenarioBusy.current = false;
      });
      return;
    }
    const err = saveScenario(db, ui, () => setDb((d) => d));
    if (err) toast(err);
    else toast('Scenario saved · draft unchanged (Preview Only)');
  };

  const applyIndex = async (index: number) => {
    if (ui.dirty && (await ask('Replace unsaved draft', 'Applying this scenario replaces your unsaved pricing inputs. Continue?', [
      { label: 'Cancel', value: 'n' },
      { label: 'Apply', value: 'y', className: 'p' },
    ])) !== 'y')
      return;
    if (index === -4) {
      toast('Legacy snapshot cannot be applied — capture or use the current Base Scenario when available');
      return;
    }
    if (mode === 'live' && liveActions) {
      const snap = index === -1 ? base : savedScenarios[index];
      if (!snap?.apiScenarioId || !snap.revision) {
        toast('Scenario revision unavailable — reload the simulator');
        return;
      }
      const label =
        index === -1
          ? 'Base Scenario'
          : displayScenarioLabel(snap.scenarioName, snap.scenarioId ?? index + 1);
      if (
        (await ask(
          'Apply scenario',
          `Apply ${label} to the Working Draft? This replaces resources and saves the working draft immediately.`,
          [
            { label: 'Cancel', value: 'n' },
            { label: 'Apply', value: 'y', className: 'p' },
          ],
        )) !== 'y'
      )
        return;
      if (scenarioBusy.current) return;
      scenarioBusy.current = true;
      void liveActions
        .applyScenarioApi(snap.apiScenarioId, snap.revision, label)
        .finally(() => {
          scenarioBusy.current = false;
        });
      return;
    }
    applyScenario(db, ui, index, setUi);
    toast((index === -1 ? 'Base Scenario' : 'Scenario') + ' applied to draft (Preview Only)');
  };

  const rowLine = (name: string, snap: ScenarioEntry, index: number, readOnlyLabel: string) => {
    const applied =
      ui.appliedScenario?.caseId === c.id &&
      ui.appliedScenario.version === v.n &&
      (index === -1 ? ui.appliedScenario.id === 'base' : ui.appliedScenario.id === snap.scenarioId);
    const active = fpCurrent === scenarioFingerprint(snap.inputs) && (index === -1 ? applied || !ui.appliedScenario : applied);
    const applyEligible =
      mode === 'live'
        ? editable && index !== -4 && scenarioSnapshotApplyReady(snap)
        : editable && (index >= 0 || (index === -1 && Boolean(base)));
    return (
      <tr key={name} className={shown === index ? 'scenario-active' : ''}>
        <td>
          <b>{name}</b>
          <small>
            {readOnlyLabel}
            {snap.created ? ` · ${fT(snap.created)}` : ''}
          </small>
        </td>
        <td className="r scenario-metric-cell">
          {metricCell(snap, 'cost', user, db, mode)}
        </td>
        <td className="r scenario-metric-cell">
          {metricCell(snap, 'rev', user, db, mode)}
        </td>
        <td className="r scenario-metric-cell">
          {metricCell(snap, 'cm', user, db, mode)}
        </td>
        <td className="r">{scenarioGm(VALUE_POLICY.onshoreExpectedGM)}</td>
        <td className="r">{scenarioGm(VALUE_POLICY.offshoreExpectedGM)}</td>
        <td>
          <button
            type="button"
            className="btn sm"
            onClick={() =>
              setUi({
                scenarioShown: shown === index ? null : { caseId: c.id, version: v.n, index },
                ...(mode === 'live' && index >= 0 ? { scenarioStagingWork: null } : {}),
              })
            }
          >
            {shown === index ? '▾' : '▸'} View
          </button>{' '}
          {applyEligible ? (
            active ? (
              <span className="bd ok">Applied</span>
            ) : (
              <button type="button" className="btn sm" onClick={() => applyIndex(index)}>
                Apply
              </button>
            )
          ) : null}{' '}
          {editable && index >= 0 && (
            <>
              <button
                type="button"
                className="btn sm d"
                onClick={() => {
                  void (async () => {
                    if (mode === 'live' && liveActions) {
                      const snap = savedScenarios[index];
                      if (!snap?.apiScenarioId || !snap.revision) {
                        toast('Scenario revision unavailable');
                        return;
                      }
                      if (
                        (await ask(
                          'Delete scenario',
                          `Delete Scenario ${snap.scenarioId}? This cannot be undone.`,
                          [
                            { label: 'Cancel', value: 'n' },
                            { label: 'Delete', value: 'y', className: 'd' },
                          ],
                        )) !== 'y'
                      )
                        return;
                      await liveActions.deleteScenarioApi(snap.apiScenarioId, snap.revision);
                      return;
                    }
                    const err = deleteScenarioAt(db, ui, index, () => setDb((d) => d));
                    if (err) toast(err);
                    else toast('Scenario deleted (Preview Only)');
                  })();
                }}
              >
                Delete
              </button>
            </>
          )}
        </td>
      </tr>
    );
  };

  const compareBlockers = userFacingScenarioBlockers(comparePayload?.comparison_blockers ?? []);
  const compareFinancialNote =
    mode === 'live' && compareBlockers.length
      ? describeSnapshotFinancialUnavailable(compareBlockers)
      : '';

  const rows =
    mode === 'live' && comparePayload
      ? liveScenarioComparisonRows(comparePayload, user, db, mode)
      : scenarioComparisonRows(c, v, workReady, compare, user, db);

  return (
    <aside className="scenario-flyout" id="scenario-flyout" role="region" aria-label="Pricing alternatives">
      <div className="scenario-flyout-heading">
        <button type="button" className="btn sm" id="scenario-back" onClick={onBack}>
          ← Back
        </button>
        <b>Pricing Alternatives · {esc(caseUserLabel(c, mode))}</b>
        <span className="mut">V{v.n}</span>
      </div>
      <div className="scenario-flyout-content">
        <div className="scenario-panel" id="scenario-panel">
          <div className="scenario-heading">
            <div>
              <span className="eyebrow">Pricing alternatives</span>
              <h3>Scenario Comparison</h3>
            </div>
          </div>
          <div className="scenario-compare-head">
            <b>Compare Pricing Scenarios</b>
            <div className="scenario-compare-selects">
              {(['from', 'to'] as const).map((key) => (
                <label key={key}>
                  {key === 'from' ? 'Compare From' : 'Compare To'}
                  <select
                    className="in"
                    data-scenario-compare={key}
                    value={compare[key]}
                    onChange={(e) => setUi({ scenarioCompare: { ...compare, [key]: e.target.value } })}
                  >
                    {base ? <option value="base">Base Scenario</option> : null}
                    {legacyBase?.apiScenarioId ? (
                      <option value={legacyBase.apiScenarioId}>{legacyRowTitle}</option>
                    ) : null}
                    <option value="current">Current Draft</option>
                    {savedScenarios.map((s) => (
                      <option key={scenarioCompareOptionValue(s)} value={scenarioCompareOptionValue(s)}>
                        {displayScenarioLabel(s.scenarioName, s.scenarioId ?? 0)}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
            </div>
          </div>
          {mode === 'live' && scenarioLowCmWarning ? (
            <div className="note e" role="status" style={{ margin: '8px 16px' }}>
              {LOW_OVERALL_CM_WARNING}
            </div>
          ) : null}
          {mode === 'live' && (
            <>
              <ScenarioFinancialNotice
                blockers={userFacingScenarioBlockers(draftFinancialBlockers)}
                warnings={draftFinancialWarnings}
              />
              {compareBlockers.length ? (
                <ScenarioFinancialNotice blockers={compareBlockers} warnings={[]} />
              ) : null}
              {compareFinancialNote ? (
                <p className="mut" style={{ fontSize: 12, margin: '0 0 8px' }}>
                  {compareFinancialNote}
                </p>
              ) : null}
            </>
          )}
          <div className="scenario-compare-result" id="scenario-compare-result">
            <div className="tw scenario-scroll">
              <table className="scenario-table">
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th className="r">From</th>
                    <th className="r">To</th>
                    <th className="r">Difference</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.label}>
                      <td>{r.label}</td>
                      <td className="r">{r.left}</td>
                      <td className="r">{r.right}</td>
                      <td className="r">{r.diff}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <div className="tw scenario-scroll">
            <table className="scenario-table">
              <thead>
                <tr>
                  <th>Scenario</th>
                  <th className="r">Total Cost</th>
                  <th className="r">Revenue</th>
                  <th className="r">CM %</th>
                  <th className="r">Onshore GM</th>
                  <th className="r">Offshore GM</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {legacyBase
                  ? rowLine(legacyRowTitle, legacyBase, -4, legacyRowHint)
                  : null}
                {base
                  ? rowLine(baseRowTitle, base, -1, baseRowHint)
                  : mode === 'live' && simV.baseScenarioMissing && !legacyBase ? (
                    <tr>
                      <td colSpan={7}>
                        <span className="note i" style={{ display: 'block', padding: 8 }}>
                          No Base Scenario for this case (historical cases are excluded from automatic Base
                          capture). Current Draft and saved scenarios remain available.
                        </span>
                      </td>
                    </tr>
                  ) : null}
                {savedScenarios.map((s, i) =>
                  rowLine(displayScenarioLabel(s.scenarioName, s.scenarioId ?? i + 1), s, i, 'Read-only snapshot'),
                )}
                <tr className={`scenario-working ${shown === -2 ? 'scenario-active' : ''}`}>
                  <td>
                    <b>Current Draft</b>
                    <small>
                      {editable ? 'Editable' : 'Read-only'}
                    </small>
                  </td>
                  <td className="r">{cell(currentRowResultResolved?.cost ?? null, 'cost', user, db, mode)}</td>
                  <td className="r">{cell(currentRowResultResolved?.rev ?? null, 'rev', user, db, mode)}</td>
                  <td className="r">{cell(currentRowResultResolved?.cm ?? null, 'cm', user, db, mode)}</td>
                  <td className="r">{scenarioGm(VALUE_POLICY.onshoreExpectedGM)}</td>
                  <td className="r">{scenarioGm(VALUE_POLICY.offshoreExpectedGM)}</td>
                  <td>
                    <button
                      type="button"
                      className="btn sm"
                      onClick={() => {
                        const opening = shown !== -2;
                        setUi({
                          scenarioShown: opening ? { caseId: c.id, version: v.n, index: -2 } : null,
                          ...(opening && mode === 'live'
                            ? { scenarioStagingWork: ui.scenarioStagingWork ?? clone(committedWorkResolved) }
                            : { scenarioStagingWork: null }),
                        });
                      }}
                    >
                      {shown === -2 ? '▾' : '▸'} View
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          {shown === -4 && legacyBase ? (
            <ScenarioReadonlyDetail label={legacyRowTitle} entry={legacyBase} user={user} db={db} mode={mode} />
          ) : null}
          {shown === -1 && base ? (
            <ScenarioReadonlyDetail label="Base Scenario" entry={base} user={user} db={db} mode={mode} />
          ) : null}
          {shown != null && shown >= 0 && savedScenarios[shown] ? (
            <ScenarioReadonlyDetail
              label={'Scenario ' + savedScenarios[shown].scenarioId}
              entry={savedScenarios[shown]}
              user={user}
              db={db}
              mode={mode}
            />
          ) : null}
          {shown === -2 && (
            <div className="scenario-detail scenario-live" id="scenario-saved-inputs">
              <div className="scenario-detail-top">
                <b>Current Draft</b>
                <span className="draft-header-actions">
                  <span className={`bd ${editable || demoRateEditable(c, ui.open!.v) ? 'pu' : 'mu'}`}>
                    {editable || demoRateEditable(c, ui.open!.v) ? 'Editable' : 'Read-only'}
                  </span>
                  {editable && (
                    <button type="button" className="btn sm p" onClick={save}>
                      Save Scenario
                    </button>
                  )}
                  {editable && ui.scenarioStagingWork && mode === 'live' && (
                    <span className="bd wa" role="status">
                      Unsaved scenario edits (not applied)
                    </span>
                  )}
                </span>
              </div>
              <div className="scenario-live-tables">
                <div className="scenario-live-table">
                  <ResourceTable
                    side="Onshore"
                    rows={stagingWorkResolved.on}
                    work={stagingWorkResolved}
                    editable={editable}
                    demoRateEd={canEditLiveRateFields(c, user, workingN, mode, liveCaseBundle)}
                    liveEstimationDropdowns={mode === 'live'}
                    liveRoleText={false}
                    user={user}
                    db={db}
                    onChange={editRow}
                    onAdd={() => {
                      const base = mode === 'live' ? (ui.scenarioStagingWork ?? clone(committedWorkResolved)) : workReady;
                      touchStagingResources(addResourceRow(base, 'Onshore'));
                    }}
                    onDup={(i) => {
                      const base = mode === 'live' ? (ui.scenarioStagingWork ?? clone(committedWorkResolved)) : workReady;
                      const next = { ...base, on: [...base.on] };
                      const ins = i + 1;
                      const dupRow =
                        mode === 'live'
                          ? liveResourceRowAfterInsert(liveStagingCostCtx, 'Onshore', ins, {
                              ...clone(base.on[i]),
                              id: newRowId(),
                            })
                          : { ...clone(base.on[i]), id: newRowId() };
                      next.on.splice(ins, 0, dupRow);
                      touchStagingResources(next);
                    }}
                    onDel={(i) => {
                      const base = mode === 'live' ? (ui.scenarioStagingWork ?? clone(committedWorkResolved)) : workReady;
                      touchStagingResources({ ...base, on: base.on.filter((_, j) => j !== i) });
                    }}
                    mode={mode}
                    hoursPerMonth={scenarioHoursPerMonth}
                  />
                </div>
                <div className="scenario-live-table">
                  <ResourceTable
                    side="Offshore"
                    rows={stagingWorkResolved.off}
                    work={stagingWorkResolved}
                    editable={editable}
                    demoRateEd={canEditLiveRateFields(c, user, workingN, mode, liveCaseBundle)}
                    liveEstimationDropdowns={mode === 'live'}
                    liveRoleText={false}
                    user={user}
                    db={db}
                    onChange={editRow}
                    onAdd={() => {
                      const base = mode === 'live' ? (ui.scenarioStagingWork ?? clone(committedWorkResolved)) : workReady;
                      touchStagingResources(addResourceRow(base, 'Offshore'));
                    }}
                    onDup={(i) => {
                      const base = mode === 'live' ? (ui.scenarioStagingWork ?? clone(committedWorkResolved)) : workReady;
                      const next = { ...base, off: [...base.off] };
                      const ins = i + 1;
                      const dupRow =
                        mode === 'live'
                          ? liveResourceRowAfterInsert(liveStagingCostCtx, 'Offshore', ins, {
                              ...clone(base.off[i]),
                              id: newRowId(),
                            })
                          : { ...clone(base.off[i]), id: newRowId() };
                      next.off.splice(ins, 0, dupRow);
                      touchStagingResources(next);
                    }}
                    onDel={(i) => {
                      const base = mode === 'live' ? (ui.scenarioStagingWork ?? clone(committedWorkResolved)) : workReady;
                      touchStagingResources({ ...base, off: base.off.filter((_, j) => j !== i) });
                    }}
                    mode={mode}
                    hoursPerMonth={scenarioHoursPerMonth}
                  />
                </div>
                <div className="scenario-live-table">
                  <AdditionalCosts
                    rows={stagingWorkResolved.odc}
                    staged={mode === 'live' ? stagingWorkResolved.odc : (ui.additionalDraft ?? stagingWorkResolved.odc)}
                    editable={editable}
                    expanded={ui.additionalExpanded ?? false}
                    pending={
                      mode === 'live'
                        ? !!ui.scenarioStagingWork &&
                          JSON.stringify(ui.scenarioStagingWork.odc) !== JSON.stringify(committedWorkResolved.odc)
                        : !!ui.additionalDraft && JSON.stringify(ui.additionalDraft) !== JSON.stringify(workReady.odc)
                    }
                    user={user}
                    db={db}
                    onToggle={() => setUi({ additionalExpanded: !ui.additionalExpanded })}
                    onField={(index, key, value) => {
                      if (mode === 'live') {
                        const base = ui.scenarioStagingWork ?? clone(committedWorkResolved);
                        const odc = clone(base.odc);
                        (odc[index] as Record<string, string>)[key] = value;
                        setUi({ scenarioStagingWork: { ...base, odc } });
                        return;
                      }
                      const draft = clone(ui.additionalDraft ?? workReady.odc);
                      (draft[index] as Record<string, string>)[key] = value;
                      setUi({ additionalDraft: draft });
                    }}
                    mode={mode}
                    onSave={() =>
                      toast(
                        mode === 'live'
                          ? 'Additional Costs in Current Draft are included when you click Save Scenario'
                          : 'Save Additional Costs from the main workspace (Preview Only)',
                      )
                    }
                  />
                </div>
              </div>
            </div>
          )}
          <p className="scenario-note mut">
            {mode === 'live'
              ? 'Save Scenario captures the staged Current Draft snapshot without changing the main workspace. Apply atomically replaces and saves the working draft from the selected scenario.'
              : 'GM reference: Onshore ' +
                Math.round(VALUE_POLICY.onshoreExpectedGM * 100) +
                '% · Offshore ' +
                Math.round(VALUE_POLICY.offshoreExpectedGM * 100) +
                '% (reference · not achieved GM)'}
          </p>
        </div>
      </div>
    </aside>
  );
}

function metricCell(
  entry: ScenarioEntry,
  kind: 'cost' | 'rev' | 'cm',
  user: DemoUser,
  db: AppDatabase,
  mode: import('../../context/AppDataContext').AppDataMode,
) {
  const raw = formatScenarioMetric(entry, kind, (val, field) => cell(val, field, user, db, mode));
  return <span className="scenario-metric-blocker">{raw}</span>;
}

function cell(
  val: number | null,
  kind: 'cost' | 'rev' | 'cm',
  user: DemoUser,
  db: AppDatabase,
  mode: import('../../context/AppDataContext').AppDataMode = 'preview',
) {
  if (kind === 'rev' && !revOk(user, db, mode)) return 'Restricted';
  if ((kind === 'cost' || kind === 'cm') && !costOk(user, db, mode)) return 'Restricted';
  if (val == null) return '—';
  return kind === 'cm' ? displayPcFraction(val, mode) : displayMoney(val, mode);
}

function scenarioGm(ref: number) {
  return Math.round(ref * 100) + '% ref';
}

function ScenarioReadonlyDetail({
  label,
  entry,
  user,
  db,
  mode = 'preview',
}: {
  label: string;
  entry: ScenarioEntry;
  user: DemoUser;
  db: AppDatabase;
  mode?: import('../../context/AppDataContext').AppDataMode;
}) {
  const snapshot = workFromScenarioInputs(entry.inputs);
  const capturedHours = entry.inputs.hoursPerMonth ?? snapshot.capturedHoursPerMonth ?? null;
  const noop = () => {};
  const metrics = entry.result;
  return (
    <div className="scenario-detail" id="scenario-saved-inputs">
      <div className="scenario-detail-top">
        <b>
          {label} · saved inputs
        </b>
        <span className="bd mu">Read-only</span>
      </div>
      <ScenarioFinancialNotice blockers={userFacingScenarioBlockers(entry.financialBlockers)} />
      <div className="scenario-metrics fin" style={{ display: 'flex', flexWrap: 'wrap', gap: 12, margin: '8px 0', fontSize: 12 }}>
        <span>
          <small className="mut">Total cost</small>
          <br />
          <b>{formatScenarioMetric(entry, 'cost', (val, kind) => cell(val, kind, user, db, mode))}</b>
        </span>
        <span>
          <small className="mut">Revenue</small>
          <br />
          <b>{formatScenarioMetric(entry, 'rev', (val, kind) => cell(val, kind, user, db, mode))}</b>
        </span>
        <span>
          <small className="mut">CM %</small>
          <br />
          <b>{formatScenarioMetric(entry, 'cm', (val, kind) => cell(val, kind, user, db, mode))}</b>
        </span>
        <span>
          <small className="mut">Onshore GM</small>
          <br />
          <b>{scenarioGm(VALUE_POLICY.onshoreExpectedGM)}</b>
        </span>
        <span>
          <small className="mut">Offshore GM</small>
          <br />
          <b>{scenarioGm(VALUE_POLICY.offshoreExpectedGM)}</b>
        </span>
      </div>
      <div className="scenario-live-tables">
        <div className="scenario-live-table">
          <ResourceTable
            side="Onshore"
            rows={snapshot.on}
            work={snapshot}
            editable={false}
            liveEstimationDropdowns={mode === 'live'}
            demoRateEd={false}
            user={user}
            db={db}
            onChange={noop}
            onAdd={noop}
            onDup={noop}
            onDel={noop}
            mode={mode}
            hoursPerMonth={capturedHours}
          />
        </div>
        <div className="scenario-live-table">
          <ResourceTable
            side="Offshore"
            rows={snapshot.off}
            work={snapshot}
            editable={false}
            liveEstimationDropdowns={mode === 'live'}
            demoRateEd={false}
            user={user}
            db={db}
            onChange={noop}
            onAdd={noop}
            onDup={noop}
            onDel={noop}
            mode={mode}
            hoursPerMonth={capturedHours}
          />
        </div>
        <div className="scenario-live-table scenario-odc">
          <AdditionalCosts
            rows={snapshot.odc}
            staged={snapshot.odc}
            editable={false}
            expanded
            pending={false}
            user={user}
            db={db}
            onToggle={noop}
            onField={noop}
            onSave={noop}
          />
        </div>
      </div>
    </div>
  );
}
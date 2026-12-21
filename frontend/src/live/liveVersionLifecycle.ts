import type { ResourceRow, OdcRow, Version } from '../domain/types';
import type { ApiFinancialPreview, ApiPricingVersion } from './apiTypes';
import { odcDefaults } from '../domain/odc';
const UNAVAIL = '—';

export function logicalWorkingVersionFromEvents(
  caseEvents: { event_type?: string; details_json?: string | Record<string, unknown> }[] | null | undefined,
): number | null {
  if (!caseEvents?.length) return null;
  let best: number | null = null;
  for (const ev of caseEvents) {
    if (ev.event_type !== 'RevisedDraftCreated') continue;
    const details =
      typeof ev.details_json === 'string'
        ? (() => {
            try {
              return JSON.parse(ev.details_json) as Record<string, unknown>;
            } catch {
              return {};
            }
          })()
        : (ev.details_json ?? {});
    const logical = Number(details.logical_version_number);
    if (Number.isFinite(logical)) best = logical;
  }
  return best;
}

export function mapCapturedVersionState(versionStatus: string | null | undefined): string {
  const raw = (versionStatus ?? '').trim();
  if (!raw || raw === 'Provisional') return 'Draft';
  if (raw === 'Submitted') return 'Submitted';
  if (raw === 'Returned') return 'Returned';
  if (raw === 'Approved') return 'Approved';
  return raw;
}

/** Editable working-draft workspace states (includes in-progress captured cohabitation). */
export function isWorkingDraftDisplayState(state: string | null | undefined): boolean {
  const s = (state ?? '').trim();
  return s === 'Draft' || s === 'Working Draft' || s === 'Provisional';
}

export function isCurrentWorkingDraftVersion(
  versionNumber: number,
  versionState: string,
  workingN: number,
): boolean {
  return versionNumber === workingN && isWorkingDraftDisplayState(versionState);
}

function draftWorkspaceTouched(on: ResourceRow[], off: ResourceRow[], costs: OdcRow[]): boolean {
  if (on.length > 0 || off.length > 0) return true;
  return costs.some((row) =>
    (['quantity', 'unitCost', 'months'] as const).some((key) => {
      const value = row[key];
      return value !== '' && value != null && String(value).trim() !== '';
    }),
  );
}

function workingDraftVersion(
  n: number,
  on: ResourceRow[],
  off: ResourceRow[],
  costs: OdcRow[],
  bench: Version['bench'] = '',
): Version {
  return {
    n,
    state: 'Draft',
    on,
    off,
    bench,
    by: UNAVAIL,
    ts: new Date().toISOString(),
    savedSig: null,
    savedRes: null,
    odc: costs,
    legacyODC: false,
    gm: null,
    gmSource: 'api',
  };
}

export function resolveAuthoritativeLogicalWorkingVersion(input: {
  draftStatus: string | null | undefined;
  backendLogicalWorkingVersion?: number | null;
  caseEvents?: { event_type?: string; details_json?: string | Record<string, unknown> }[] | null;
  assembled?: Version[];
}): number | null {
  const status = (input.draftStatus ?? '').trim();
  if (status !== 'Editable') return null;
  if (typeof input.backendLogicalWorkingVersion === 'number' && Number.isFinite(input.backendLogicalWorkingVersion)) {
    return input.backendLogicalWorkingVersion;
  }
  const fromEvent = logicalWorkingVersionFromEvents(input.caseEvents);
  if (fromEvent != null) return fromEvent;
  const assembled = input.assembled ?? [];
  const tail = assembled[assembled.length - 1];
  if (!tail) return null;
  if (tail.state === 'Returned' || tail.state === 'Approved' || tail.state === 'Submitted') {
    return tail.n + 1;
  }
  if (tail.state === 'Draft' || tail.state === 'Working Draft') return tail.n;
  return null;
}

export function syncPricingCaseWorkingVersions(
  pricingCase: import('../domain/types').PricingCase,
  input: {
    draftStatus: string | null | undefined;
    backendLogicalWorkingVersion?: number | null;
    caseEvents?: { event_type?: string; details_json?: string | Record<string, unknown> }[] | null;
    on: ResourceRow[];
    off: ResourceRow[];
    costs: OdcRow[];
    bench?: Version['bench'];
  },
): import('../domain/types').PricingCase {
  const logical = resolveAuthoritativeLogicalWorkingVersion({
    draftStatus: input.draftStatus,
    backendLogicalWorkingVersion: input.backendLogicalWorkingVersion,
    caseEvents: input.caseEvents,
    assembled: pricingCase.vs,
  });
  if (logical == null) return pricingCase;
  const vs = ensureActiveWorkingVersionStub(
    pricingCase.vs,
    logical,
    input.on,
    input.off,
    input.costs,
    input.bench ?? '',
  );
  return vs === pricingCase.vs ? pricingCase : { ...pricingCase, vs };
}

export type VersionDropdownOption = { n: number; label: string; state: string; isCurrentDraft: boolean };

export function buildVersionDropdownOptions(
  pricingCase: import('../domain/types').PricingCase,
  workingN: number,
): VersionDropdownOption[] {
  return pricingCase.vs.map((ver) => {
    const isCurrentDraft = isCurrentWorkingDraftVersion(ver.n, ver.state, workingN);
    const role = isCurrentDraft ? 'current draft' : 'historical';
    return {
      n: ver.n,
      state: ver.state,
      isCurrentDraft,
      label: `V${ver.n} — ${role} (${ver.state})`,
    };
  });
}

export function assemblePricingVersions(input: {
  versions: ApiPricingVersion[];
  draftStatus: string | null | undefined;
  backendLogicalWorkingVersion?: number | null;
  on: ResourceRow[];
  off: ResourceRow[];
  costs: OdcRow[];
  bench?: Version['bench'];
  financial: ApiFinancialPreview | null;
  caseEvents?: { event_type?: string; details_json?: string | Record<string, unknown> }[] | null;
}): Version[] {
  const { versions, draftStatus, on, off, costs, caseEvents, backendLogicalWorkingVersion } = input;
  const bench = input.bench ?? '';
  const sorted = [...versions]
    .filter((v) => v.version_number != null)
    .sort((a, b) => Number(a.version_number) - Number(b.version_number));
  const stubs: Version[] = sorted.map((row) => ({
    n: Number(row.version_number),
    state: mapCapturedVersionState(row.version_status),
    on: [],
    off: [],
    bench: '',
    by: UNAVAIL,
    ts: row.approved_at ?? new Date(0).toISOString(),
    savedSig: `historical-${row.version_number}`,
    savedRes: null,
    odc: odcDefaults(),
    lifecycle: undefined,
  }));

  const status = (draftStatus ?? 'Editable').trim();
  if (status === 'Editable') {
    const fromEvent = backendLogicalWorkingVersion ?? logicalWorkingVersionFromEvents(caseEvents);
    const maxCaptured = sorted.length ? Math.max(...sorted.map((row) => Number(row.version_number))) : 0;
    if (fromEvent == null && maxCaptured > 0) {
      const top = sorted[sorted.length - 1];
      const topState = mapCapturedVersionState(top.version_status);
      if (topState === 'Draft') {
        const capturedStatus = (sorted[sorted.length - 1]?.version_status ?? '').trim();
        const workingState =
          capturedStatus === 'Provisional' ? 'Working Draft' : 'Draft';
        return stubs.map((stub) =>
          stub.n === maxCaptured
            ? { ...stub, state: workingState, on, off, odc: costs, bench }
            : stub,
        );
      }
      const logicalAfterRework = maxCaptured + 1;
      if (
        (topState === 'Returned' || topState === 'Approved') &&
        !stubs.some((s) => s.n === logicalAfterRework)
      ) {
        return [...stubs, workingDraftVersion(logicalAfterRework, on, off, costs, bench)];
      }
      if (draftWorkspaceTouched(on, off, costs)) {
        return [...stubs, workingDraftVersion(logicalAfterRework, on, off, costs, bench)];
      }
      return stubs;
    }
    if (fromEvent != null && maxCaptured > 0 && !stubs.some((s) => s.n === fromEvent)) {
      return [...stubs, workingDraftVersion(fromEvent, on, off, costs, bench)];
    }
    const workingN = fromEvent ?? 1;
    if (fromEvent != null && stubs.some((s) => s.n === fromEvent)) {
      return stubs.map((stub) => (stub.n === fromEvent ? { ...stub, on, off, odc: costs, bench } : stub));
    }
    return [...stubs, workingDraftVersion(workingN, on, off, costs, bench)];
  }

  if (stubs.length) {
    return stubs;
  }

  return [
    {
      n: 1,
      state: 'Draft',
      on,
      off,
      bench,
      by: UNAVAIL,
      ts: new Date().toISOString(),
      savedSig: null,
      savedRes: null,
      odc: costs,
      legacyODC: false,
      gm: null,
      gmSource: 'api',
    },
  ];
}

export function defaultOpenVersionNumber(versions: Version[]): number {
  if (!versions.length) return 1;
  return versions[versions.length - 1].n;
}

export function ensureActiveWorkingVersionStub(
  versions: Version[],
  activeN: number,
  on: ResourceRow[],
  off: ResourceRow[],
  costs: OdcRow[],
  bench: Version['bench'] = '',
): Version[] {
  if (versions.some((v) => v.n === activeN)) {
    return versions.map((stub) =>
      stub.n === activeN ? { ...stub, on, off, odc: costs, bench, state: 'Draft' } : stub,
    );
  }
  return [...versions, workingDraftVersion(activeN, on, off, costs, bench)];
}

/** Choose workspace version after hydration; prefer backend logical working version over captured-only latest. */
export function resolveOpenVersionNumber(input: {
  assembled: Version[];
  draftStatus: string | null | undefined;
  logicalWorkingVersionNumber?: number | null;
  preferredVersion?: number | null;
  preserveWorkingVersion?: boolean;
  previousOpenVersion?: number | null;
}): number {
  const { assembled, draftStatus, logicalWorkingVersionNumber, preferredVersion, preserveWorkingVersion, previousOpenVersion } =
    input;
  const assembledNums = new Set(assembled.map((v) => v.n));
  if (
    preserveWorkingVersion === true &&
    previousOpenVersion != null &&
    assembledNums.has(previousOpenVersion)
  ) {
    return previousOpenVersion;
  }
  if (preferredVersion != null && assembledNums.has(preferredVersion)) {
    return preferredVersion;
  }
  if (typeof logicalWorkingVersionNumber === 'number' && assembledNums.has(logicalWorkingVersionNumber)) {
    return logicalWorkingVersionNumber;
  }
  if ((draftStatus ?? '').trim() === 'Editable') {
    const draftish = [...assembled].reverse().find((v) => v.state === 'Draft' || v.state === 'Working Draft');
    if (draftish) return draftish.n;
  }
  return defaultOpenVersionNumber(assembled);
}
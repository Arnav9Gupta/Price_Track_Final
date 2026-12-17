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
): Version {
  return {
    n,
    state: 'Draft',
    on,
    off,
    bench: 0,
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

export function assemblePricingVersions(input: {
  versions: ApiPricingVersion[];
  draftStatus: string | null | undefined;
  on: ResourceRow[];
  off: ResourceRow[];
  costs: OdcRow[];
  financial: ApiFinancialPreview | null;
  caseEvents?: { event_type?: string; details_json?: string | Record<string, unknown> }[] | null;
}): Version[] {
  const { versions, draftStatus, on, off, costs, caseEvents } = input;
  const sorted = [...versions]
    .filter((v) => v.version_number != null)
    .sort((a, b) => Number(a.version_number) - Number(b.version_number));
  const stubs: Version[] = sorted.map((row) => ({
    n: Number(row.version_number),
    state: mapCapturedVersionState(row.version_status),
    on: [],
    off: [],
    bench: 0,
    by: UNAVAIL,
    ts: row.approved_at ?? new Date(0).toISOString(),
    savedSig: `historical-${row.version_number}`,
    savedRes: null,
    odc: odcDefaults(),
    lifecycle: undefined,
  }));

  const status = (draftStatus ?? 'Editable').trim();
  if (status === 'Editable') {
    const fromEvent = logicalWorkingVersionFromEvents(caseEvents);
    const maxCaptured = sorted.length ? Math.max(...sorted.map((row) => Number(row.version_number))) : 0;
    if (fromEvent == null && maxCaptured > 0) {
      const top = sorted[sorted.length - 1];
      const topState = mapCapturedVersionState(top.version_status);
      if (topState === 'Draft') {
        return stubs.map((stub) =>
          stub.n === maxCaptured ? { ...stub, on, off, odc: costs } : stub,
        );
      }
      const logicalAfterRework = maxCaptured + 1;
      if (
        (topState === 'Returned' || topState === 'Approved') &&
        !stubs.some((s) => s.n === logicalAfterRework)
      ) {
        return [...stubs, workingDraftVersion(logicalAfterRework, on, off, costs)];
      }
      if (draftWorkspaceTouched(on, off, costs)) {
        return [...stubs, workingDraftVersion(logicalAfterRework, on, off, costs)];
      }
      return stubs;
    }
    if (fromEvent != null && maxCaptured > 0 && !stubs.some((s) => s.n === fromEvent)) {
      return [...stubs, workingDraftVersion(fromEvent, on, off, costs)];
    }
    const workingN = fromEvent ?? 1;
    if (fromEvent != null && stubs.some((s) => s.n === fromEvent)) {
      return stubs.map((stub) => (stub.n === fromEvent ? { ...stub, on, off, odc: costs } : stub));
    }
    return [...stubs, workingDraftVersion(workingN, on, off, costs)];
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
      bench: 0,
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
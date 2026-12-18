import { describe, expect, it } from 'vitest';
import type { ApiPricingVersion } from './apiTypes';
import type { LiveCaseBundle } from '../context/AppDataContext';
import type { PricingCase } from '../domain/types';
import { activeWorkingVersionNumber, canEditLiveWorkingDraft } from '../domain/permissions';
import { enrichCaseFromWorkspace } from './liveMappers';
import {
  applyLiveApprovalState,
  type ApprovalDetail,
} from './liveApprovalRoute';
import {
  assemblePricingVersions,
  buildVersionDropdownOptions,
  resolveAuthoritativeLogicalWorkingVersion,
  resolveOpenVersionNumber,
  syncPricingCaseWorkingVersions,
} from './liveVersionLifecycle';

/** Mirrors hydrateCase version assembly after Save Draft when only V2 is captured in SQL. */
function hydrateVersionsLikePt5a(input: {
  versions: ApiPricingVersion[];
  draftStatus: string;
  logicalWorking: number;
  onCount?: number;
  preserveWorkingVersion?: boolean;
  previousOpenVersion?: number;
}) {
  const on = Array.from({ length: input.onCount ?? 1 }, (_, i) => ({
    draft_resource_id: `dr${i}`,
    category_snapshot: 'Billable',
    role_ref: 'Dev',
    experience_snapshot: 'Senior',
    people: 1,
    months: 12,
    billability_pct: 100,
    notes: '',
    unused_capacity_covered: false,
    location_type: 'Onshore',
    rate_source_ref: 'card',
    rate_currency: 'USD',
    effective_cost_rate: 50,
    effective_price_rate: 100,
    original_cost_rate: 50,
    original_price_rate: 100,
  }));
  const off: typeof on = [];
  const costs: { label: string; amount: number }[] = [];
  let pricingCase = enrichCaseFromWorkspace(
    { vs: [], ev: [], status: 'Rework Required' } as PricingCase,
    {
      on,
      off,
      costs: [],
      versions: input.versions,
      financial: null,
      opp: null,
      draftStatus: input.draftStatus,
      backendLogicalWorkingVersion: input.logicalWorking,
      caseEvents: [
        {
          event_type: 'RevisedDraftCreated',
          details_json: JSON.stringify({ logical_version_number: input.logicalWorking }),
        },
      ],
    },
  );
  pricingCase = syncPricingCaseWorkingVersions(pricingCase, {
    draftStatus: input.draftStatus,
    backendLogicalWorkingVersion: input.logicalWorking,
    caseEvents: [],
    on: pricingCase.vs.at(-1)?.on ?? [],
    off: pricingCase.vs.at(-1)?.off ?? [],
    costs: pricingCase.vs.at(-1)?.odc ?? [],
  });
  const authoritativeLogical = resolveAuthoritativeLogicalWorkingVersion({
    draftStatus: input.draftStatus,
    backendLogicalWorkingVersion: input.logicalWorking,
    caseEvents: [],
    assembled: pricingCase.vs,
  });
  const openN = resolveOpenVersionNumber({
    assembled: pricingCase.vs,
    draftStatus: input.draftStatus,
    logicalWorkingVersionNumber: authoritativeLogical,
    preserveWorkingVersion: input.preserveWorkingVersion,
    previousOpenVersion: input.previousOpenVersion,
  });
  const returnedDetail: ApprovalDetail = {
    request: { status: 'ChangesRequested', version_id: 'v2-uuid' },
    steps: [],
    decisions: [],
  };
  pricingCase = applyLiveApprovalState(pricingCase, input.versions, returnedDetail);
  pricingCase = syncPricingCaseWorkingVersions(pricingCase, {
    draftStatus: input.draftStatus,
    backendLogicalWorkingVersion: input.logicalWorking,
    caseEvents: [],
    on: pricingCase.vs.find((v) => v.n === input.logicalWorking)?.on ?? [],
    off: pricingCase.vs.find((v) => v.n === input.logicalWorking)?.off ?? [],
    costs: pricingCase.vs.find((v) => v.n === input.logicalWorking)?.odc ?? [],
  });
  const finalOpen = resolveOpenVersionNumber({
    assembled: pricingCase.vs,
    draftStatus: input.draftStatus,
    logicalWorkingVersionNumber: authoritativeLogical,
    preserveWorkingVersion: input.preserveWorkingVersion,
    previousOpenVersion: input.previousOpenVersion ?? openN,
  });
  const bundle = {
    draftStatus: input.draftStatus,
    logicalWorkingVersionNumber: authoritativeLogical,
    activeWorkingVersionNumber: authoritativeLogical,
    openVersionNumber: finalOpen,
    resourcesWritable: true,
  } as LiveCaseBundle;
  return { pricingCase, bundle, openVersionNumber: finalOpen };
}

describe('hydrate + Save Draft version dropdown lifecycle', () => {
  const capturedV2Only: ApiPricingVersion[] = [
    {
      version_id: 'v2-uuid',
      version_number: 2,
      version_status: 'Returned',
      approved_at: '2026-01-01T00:00:00Z',
    },
  ];

  it('assembles V2 Returned and logical V3 without a pricing_version row for V3', () => {
    const assembledOnly = assemblePricingVersions({
      versions: capturedV2Only,
      draftStatus: 'Editable',
      backendLogicalWorkingVersion: 3,
      on: [],
      off: [],
      costs: [],
      financial: null,
      caseEvents: null,
    });
    expect(assembledOnly.map((v) => v.n)).toEqual([2, 3]);
    expect(assembledOnly.find((v) => v.n === 2)?.state).toBe('Returned');
    expect(assembledOnly.find((v) => v.n === 3)?.state).toBe('Draft');
  });

  it('retains V3 after post-approval re-sync and exposes it in the dropdown', () => {
    const first = hydrateVersionsLikePt5a({
      versions: capturedV2Only,
      draftStatus: 'Editable',
      logicalWorking: 3,
    });
    expect(first.pricingCase.vs.map((v) => v.n)).toEqual([2, 3]);
    expect(first.openVersionNumber).toBe(3);
    const workingN = activeWorkingVersionNumber(first.pricingCase, first.bundle);
    const options = buildVersionDropdownOptions(first.pricingCase, workingN);
    expect(options.some((o) => o.n === 3 && o.isCurrentDraft)).toBe(true);
    expect(options.find((o) => o.n === 2)?.label).toContain('historical');
    expect(canEditLiveWorkingDraft(first.pricingCase, 3, first.bundle)).toBe(true);
    expect(canEditLiveWorkingDraft(first.pricingCase, 2, first.bundle)).toBe(false);

    const afterSave = hydrateVersionsLikePt5a({
      versions: capturedV2Only,
      draftStatus: 'Editable',
      logicalWorking: 3,
      preserveWorkingVersion: true,
      previousOpenVersion: 3,
    });
    expect(afterSave.pricingCase.vs.map((v) => v.n)).toEqual([2, 3]);
    expect(afterSave.openVersionNumber).toBe(3);
    const afterOptions = buildVersionDropdownOptions(
      afterSave.pricingCase,
      activeWorkingVersionNumber(afterSave.pricingCase, afterSave.bundle),
    );
    expect(afterOptions.some((o) => o.n === 3)).toBe(true);
  });
});
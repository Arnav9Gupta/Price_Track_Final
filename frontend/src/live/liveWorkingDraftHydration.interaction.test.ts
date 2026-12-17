import { describe, expect, it } from 'vitest';
import type { PricingCase, Version } from '../domain/types';
import type { LiveCaseBundle } from '../context/AppDataContext';
import { activeWorkingVersionNumber, canEditLiveWorkingDraft } from '../domain/permissions';
import {
  ensureActiveWorkingVersionStub,
  resolveOpenVersionNumber,
} from './liveVersionLifecycle';

describe('working draft hydration/version selection', () => {
  const returnedV2: Version = {
    n: 2,
    state: 'Returned',
    on: [],
    off: [],
    bench: 0,
    by: 'x',
    ts: '1',
    savedSig: 'historical-2',
    savedRes: null,
    odc: [],
  };

  it('keeps V3 selected after save-style hydration when backend reports logical working version', () => {
    const assembled = ensureActiveWorkingVersionStub([returnedV2], 3, [], [], []);
    const openN = resolveOpenVersionNumber({
      assembled,
      draftStatus: 'Editable',
      logicalWorkingVersionNumber: 3,
      preserveWorkingVersion: true,
      previousOpenVersion: 3,
    });
    expect(openN).toBe(3);
    const c = { vs: assembled, status: 'In Progress' } as PricingCase;
    const bundle = {
      draftStatus: 'Editable',
      activeWorkingVersionNumber: 3,
      logicalWorkingVersionNumber: 3,
      resourcesWritable: true,
    } as LiveCaseBundle;
    expect(activeWorkingVersionNumber(c, bundle)).toBe(3);
    expect(canEditLiveWorkingDraft(c, 3, bundle)).toBe(true);
    expect(canEditLiveWorkingDraft(c, 2, bundle)).toBe(false);
  });

  it('prefers logical V3 over captured V2 Returned when reopening case', () => {
    const assembled = [returnedV2];
    const openN = resolveOpenVersionNumber({
      assembled: ensureActiveWorkingVersionStub(assembled, 3, [], [], []),
      draftStatus: 'Editable',
      logicalWorkingVersionNumber: 3,
    });
    expect(openN).toBe(3);
  });
});
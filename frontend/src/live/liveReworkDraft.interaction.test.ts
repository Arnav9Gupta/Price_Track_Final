import { describe, expect, it } from 'vitest';
import type { PricingCase } from '../domain/types';
import type { LiveCaseBundle } from '../context/AppDataContext';
import {
  isReworkCreateRevisionBlock,
  latestReturnedVersionNumber,
  needsExplicitReworkRevision,
} from './liveReworkDraft';

describe('liveReworkDraft', () => {
  it('detects rework reopen block copy', () => {
    expect(
      isReworkCreateRevisionBlock(
        'Returned pricing requires explicit revised draft creation — confirm Create editable draft',
      ),
    ).toBe(true);
  });

  it('requires explicit revision when locked on rework', () => {
    const c = {
      vs: [{ n: 2, state: 'Returned' }],
    } as PricingCase;
    const bundle = {
      draftStatus: 'Locked',
      reopenPermitted: false,
      reopenBlockReason: 'Returned pricing requires explicit revised draft creation — confirm Create editable draft',
    } as LiveCaseBundle;
    expect(needsExplicitReworkRevision(bundle, c)).toEqual({ required: true, sourceVersion: 2 });
  });

  it('finds latest returned version for branching', () => {
    const c = {
      vs: [{ n: 1, state: 'Approved' }, { n: 2, state: 'Returned' }],
    } as PricingCase;
    expect(latestReturnedVersionNumber(c)).toBe(2);
  });
});
import { describe, expect, it } from 'vitest';
import { mergeUnsavedBenchAfterHydrate } from './liveHydrationWork';
import { assemblePricingVersions } from './liveVersionLifecycle';
import type { ApiPricingVersion } from './apiTypes';

describe('unsaved bench hydration', () => {
  it('preserves unsaved bench when the working copy was dirty', () => {
    const hydrated = { on: [], off: [], bench: 5, odc: [] };
    const previous = { on: [], off: [], bench: 8, odc: [] };
    expect(mergeUnsavedBenchAfterHydrate(previous, hydrated, true).bench).toBe(8);
    expect(mergeUnsavedBenchAfterHydrate(previous, hydrated, false).bench).toBe(5);
  });

  it('hydrates working-draft bench from assemble input instead of hardcoded zero', () => {
    const versions: ApiPricingVersion[] = [
      {
        version_id: 'v1',
        version_number: 1,
        version_status: 'Provisional',
        approved_at: null,
        source_draft_id: null,
        captured_draft_revision: null,
      },
    ];
    const vs = assemblePricingVersions({
      versions,
      draftStatus: 'Editable',
      on: [],
      off: [],
      costs: [],
      bench: 5,
      financial: null,
    });
    expect(vs[0].bench).toBe(5);
  });
});

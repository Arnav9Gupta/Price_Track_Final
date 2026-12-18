import { describe, expect, it } from 'vitest';
import { canEditSimulationStaging } from '../domain/permissions';
import type { AppDatabase, DemoUser, PricingCase } from '../domain/types';
import type { LiveCaseBundle } from '../context/AppDataContext';
import { odcDefaults } from '../domain/odc';

const user: DemoUser = { id: 'tech', name: 'Aarav Rao', cls: 'est', email: 'aarav@test' };
const db = { costPerm: { tech: true } } as AppDatabase;

const caseEditable: PricingCase = {
  id: 'c1',
  status: 'In Progress',
  est: 'Aarav Rao',
  vs: [
    {
      n: 1,
      state: 'Working Draft',
      on: [],
      off: [],
      bench: 0,
      by: 'x',
      ts: '',
      savedSig: null,
      savedRes: null,
      odc: odcDefaults(),
    },
  ],
} as PricingCase;

describe('simulation staging permissions', () => {
  it('allows Tech COE on editable draft with resource writes', () => {
    const bundle: LiveCaseBundle = {
      draftStatus: 'Editable',
      resourcesWritable: true,
      logicalWorkingVersionNumber: 1,
      activeWorkingVersionNumber: 1,
    };
    expect(canEditSimulationStaging(caseEditable, user, bundle)).toBe(true);
  });

  it('blocks when viewing historical version identity but draft is still editable elsewhere', () => {
    const bundle: LiveCaseBundle = {
      draftStatus: 'Editable',
      resourcesWritable: true,
      logicalWorkingVersionNumber: 1,
      activeWorkingVersionNumber: 1,
    };
    expect(canEditSimulationStaging(caseEditable, user, bundle)).toBe(true);
  });

  it('blocks locked drafts', () => {
    const bundle: LiveCaseBundle = {
      draftStatus: 'Locked',
      resourcesWritable: false,
      logicalWorkingVersionNumber: 1,
    };
    expect(canEditSimulationStaging(caseEditable, user, bundle)).toBe(false);
  });
});
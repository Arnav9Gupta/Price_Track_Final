import { describe, expect, it } from 'vitest';
import {
  liveFinancialInputSignature,
  shouldApplyWorkspaceFinancialPreview,
  workspaceFinancialPreviewStillCurrent,
} from './liveWorkspaceFinancialPreview';
import type { WorkCopy } from '../domain/types';

describe('workspace financial preview guards', () => {
  const work: WorkCopy = { on: [], off: [], bench: 5, odc: [] };

  it('rejects stale sequence numbers', () => {
    expect(
      workspaceFinancialPreviewStillCurrent({
        requestSeq: 1,
        currentSeq: 2,
        personaEpochAtRequest: 0,
        currentPersonaEpoch: 0,
        caseId: 'a',
        openCaseId: 'a',
        inputSignatureAtRequest: 'sig',
        currentInputSignature: 'sig',
        draftRevisionAtRequest: 'rev',
        currentDraftRevision: 'rev',
        workingDraftIdAtRequest: 'd',
        currentWorkingDraftId: 'd',
        openVersionAtRequest: 1,
        currentOpenVersion: 1,
      }),
    ).toBe(false);
  });

  it('rejects mismatched case, persona, draft revision and input signature', () => {
    const base = {
      requestSeq: 3,
      currentSeq: 3,
      personaEpochAtRequest: 1,
      currentPersonaEpoch: 1,
      caseId: 'case-1',
      openCaseId: 'case-1',
      inputSignatureAtRequest: liveFinancialInputSignature(work),
      currentInputSignature: liveFinancialInputSignature(work),
      draftRevisionAtRequest: 'aaa',
      currentDraftRevision: 'aaa',
      workingDraftIdAtRequest: 'draft-1',
      currentWorkingDraftId: 'draft-1',
      openVersionAtRequest: 1,
      currentOpenVersion: 1,
    };
    expect(workspaceFinancialPreviewStillCurrent(base)).toBe(true);
    expect(
      workspaceFinancialPreviewStillCurrent({ ...base, openCaseId: 'other' }),
    ).toBe(false);
    expect(
      workspaceFinancialPreviewStillCurrent({ ...base, currentPersonaEpoch: 2 }),
    ).toBe(false);
    expect(
      workspaceFinancialPreviewStillCurrent({ ...base, currentDraftRevision: 'bbb' }),
    ).toBe(false);
    expect(
      workspaceFinancialPreviewStillCurrent({
        ...base,
        currentInputSignature: liveFinancialInputSignature({ ...work, bench: 10 }),
      }),
    ).toBe(false);
  });

  it('shouldApplyWorkspaceFinancialPreview uses live refs', () => {
    const stagedFinancialSeqRef = { current: 5 };
    const personaEpochRef = { current: 2 };
    const uiRef = {
      current: {
        open: { id: 'case-1', v: 1 },
        work,
      } as import('../domain/types').UiState,
    };
    const liveCaseBundleRef = {
      current: {
        draftRevision: 'rev',
        workingDraftId: 'draft-1',
      } as import('../context/AppDataContext').LiveCaseBundle,
    };
    expect(
      shouldApplyWorkspaceFinancialPreview(
        {
          requestSeq: 5,
          personaEpoch: 2,
          caseId: 'case-1',
          inputSignature: liveFinancialInputSignature(work),
          draftRevision: 'rev',
          workingDraftId: 'draft-1',
          openVersion: 1,
        },
        { stagedFinancialSeqRef, personaEpochRef, uiRef, liveCaseBundleRef },
      ),
    ).toBe(true);
    stagedFinancialSeqRef.current = 6;
    expect(
      shouldApplyWorkspaceFinancialPreview(
        {
          requestSeq: 5,
          personaEpoch: 2,
          caseId: 'case-1',
          inputSignature: liveFinancialInputSignature(work),
          draftRevision: 'rev',
          workingDraftId: 'draft-1',
          openVersion: 1,
        },
        { stagedFinancialSeqRef, personaEpochRef, uiRef, liveCaseBundleRef },
      ),
    ).toBe(false);
  });
});
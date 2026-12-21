import type { LiveCaseBundle } from '../context/AppDataContext';
import type { UiState, WorkCopy } from '../domain/types';
import { resourceWorkSig } from './liveResourceBaseline';

export type WorkspaceFinancialPreviewRefs = {
  stagedFinancialSeqRef: { current: number };
  personaEpochRef: { current: number };
  uiRef: { current: UiState };
  liveCaseBundleRef: { current: LiveCaseBundle | null };
};

export type WorkspaceFinancialPreviewContext = {
  requestSeq: number;
  personaEpoch: number;
  caseId: string;
  inputSignature: string;
  draftRevision: string | null | undefined;
  workingDraftId: string | null | undefined;
  openVersion: number | null | undefined;
};

/** Signature of staged inputs sent to POST /draft/financial-calculate. */
export function liveFinancialInputSignature(work: WorkCopy): string {
  return `${resourceWorkSig(work)}|${JSON.stringify(work.odc)}`;
}

export function workspaceFinancialPreviewStillCurrent(args: {
  requestSeq: number;
  currentSeq: number;
  personaEpochAtRequest: number;
  currentPersonaEpoch: number;
  caseId: string;
  openCaseId: string | undefined;
  inputSignatureAtRequest: string;
  currentInputSignature: string;
  draftRevisionAtRequest: string | null | undefined;
  currentDraftRevision: string | null | undefined;
  workingDraftIdAtRequest: string | null | undefined;
  currentWorkingDraftId: string | null | undefined;
  openVersionAtRequest: number | null | undefined;
  currentOpenVersion: number | undefined;
}): boolean {
  if (args.requestSeq !== args.currentSeq) return false;
  if (args.personaEpochAtRequest !== args.currentPersonaEpoch) return false;
  if (args.caseId !== args.openCaseId) return false;
  if (args.inputSignatureAtRequest !== args.currentInputSignature) return false;
  if (
    args.draftRevisionAtRequest &&
    args.currentDraftRevision &&
    args.draftRevisionAtRequest !== args.currentDraftRevision
  ) {
    return false;
  }
  if (
    args.workingDraftIdAtRequest &&
    args.currentWorkingDraftId &&
    args.workingDraftIdAtRequest !== args.currentWorkingDraftId
  ) {
    return false;
  }
  if (
    args.openVersionAtRequest != null &&
    args.currentOpenVersion != null &&
    args.openVersionAtRequest !== args.currentOpenVersion
  ) {
    return false;
  }
  return true;
}

export function shouldApplyWorkspaceFinancialPreview(
  ctx: WorkspaceFinancialPreviewContext,
  refs: WorkspaceFinancialPreviewRefs,
): boolean {
  const work = refs.uiRef.current.work;
  const currentSig = work ? liveFinancialInputSignature(work) : ctx.inputSignature;
  return workspaceFinancialPreviewStillCurrent({
    requestSeq: ctx.requestSeq,
    currentSeq: refs.stagedFinancialSeqRef.current,
    personaEpochAtRequest: ctx.personaEpoch,
    currentPersonaEpoch: refs.personaEpochRef.current,
    caseId: ctx.caseId,
    openCaseId: refs.uiRef.current.open?.id,
    inputSignatureAtRequest: ctx.inputSignature,
    currentInputSignature: currentSig,
    draftRevisionAtRequest: ctx.draftRevision,
    currentDraftRevision: refs.liveCaseBundleRef.current?.draftRevision,
    workingDraftIdAtRequest: ctx.workingDraftId,
    currentWorkingDraftId: refs.liveCaseBundleRef.current?.workingDraftId ?? null,
    openVersionAtRequest: ctx.openVersion,
    currentOpenVersion: refs.uiRef.current.open?.v,
  });
}
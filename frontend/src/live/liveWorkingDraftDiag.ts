import type { LiveCaseBundle } from '../context/AppDataContext';
import type { PricingCase } from '../domain/types';
import { activeWorkingVersionNumber, canEditLiveWorkingDraft } from '../domain/permissions';
import type { CaseCheck } from '../domain/caseChecks';

/** Dev-only structured log for rework/version regressions (no credentials). */
export function logWorkingDraftDiag(
  phase: string,
  input: {
    caseId?: string;
    pricingCase?: PricingCase | null;
    bundle?: LiveCaseBundle | null;
    selectedVersion?: number | null;
    blockers?: CaseCheck[];
    footerBranch?: string;
  },
): void {
  if (!import.meta.env.DEV) return;
  const c = input.pricingCase;
  const b = input.bundle;
  const readiness = (b?.approvalReadiness ?? null) as { blockers?: string[]; ready?: boolean } | null;
  console.info('[live-working-draft]', phase, {
    case_id: input.caseId ?? c?.id,
    case_status: c?.status,
    draft_status: b?.draftStatus ?? null,
    current_revision: b?.draftRevision ?? null,
    saved_revision: b?.savedRevision ?? null,
    latest_captured_version: b?.latestCapturedVersionNumber ?? null,
    latest_captured_version_status: b?.latestCapturedVersionStatus ?? null,
    logical_working_version: b?.logicalWorkingVersionNumber ?? null,
    active_working_draft_version: c ? activeWorkingVersionNumber(c, b) : null,
    assembled_versions: c?.vs.map((v) => `${v.n}:${v.state}`) ?? [],
    selected_version: input.selectedVersion ?? null,
    pendingApprovalRequestId: b?.pendingApprovalRequestId ?? null,
    canEditLiveWorkingDraft:
      c && input.selectedVersion != null
        ? canEditLiveWorkingDraft(c, input.selectedVersion, b)
        : null,
    approval_readiness: readiness,
    submit_blockers: input.blockers?.filter((row) => !row[0]).map((row) => row[1]) ?? [],
    footer_branch: input.footerBranch ?? null,
  });
}
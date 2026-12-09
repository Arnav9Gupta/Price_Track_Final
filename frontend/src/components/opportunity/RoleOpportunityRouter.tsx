import { findCase } from '../../preview/previewActions';
import { latest } from '../../domain/permissions';
import { useAppData } from '../../context/AppDataContext';
import { opportunityViewForUser, usesDedicatedOpportunityPage } from '../../live/roleOpportunityView';
import { EmployeeCostRequestPage } from './EmployeeCostRequestPage';
import { PricingApprovalReviewPage } from './PricingApprovalReviewPage';
import { postApprovalDecision } from '../../services/liveApiAdapter';
import { pendingRequestId, liveMyApprovalStep } from '../../live/liveApprovalRoute';
import type { VersionApprovalDetail } from '../../live/liveApprovalByVersion';

export function RoleOpportunityRouter() {
  const {
    ui,
    user,
    db,
    mode,
    liveActions,
    liveCaseBundle,
    closeCase,
    deckBack,
    toast,
    persist,
    liveSessionUserId,
  } = useAppData();

  if (!ui.open || !ui.work) return null;
  const c = findCase(db, ui.open.id);
  if (!c) return null;
  const v = c.vs.find((row) => row.n === ui.open!.v) ?? latest(c);
  const viewKind = opportunityViewForUser(user);
  if (!usesDedicatedOpportunityPage(viewKind)) return null;

  const onBack = () => (ui.navStack?.length ? deckBack() : closeCase());

  const persistFn = () => {
    if (typeof persist === 'function') persist();
  };

  if (viewKind === 'employee_cost_request') {
    return (
      <EmployeeCostRequestPage
        c={c}
        v={v}
        user={user}
        db={db}
        mode={mode}
        onBack={onBack}
        onClose={closeCase}
        persist={persistFn}
      />
    );
  }

  if (viewKind === 'pricing_approval_review') {
    return (
      <PricingApprovalReviewPage
        c={c}
        v={v}
        work={ui.work}
        user={user}
        db={db}
        mode={mode}
        liveCaseBundle={liveCaseBundle ?? null}
        sessionUserId={liveSessionUserId ?? null}
        onBack={onBack}
        onClose={closeCase}
        onDecide={(decision, reason) => {
          if (mode === 'live') {
            const details =
              (liveCaseBundle?.approvalDetailsByVersion as Record<number, VersionApprovalDetail | null> | null) ??
              null;
            const reviewV =
              [...c.vs]
                .sort((a, b) => b.n - a.n)
                .find((row) => details?.[row.n]?.request) ?? latest(c);
            const detail = (details?.[reviewV.n] ?? null) as Parameters<typeof liveMyApprovalStep>[0];
            const requestId = pendingRequestId(detail);
            const step = liveMyApprovalStep(detail, liveSessionUserId ?? null);
            if (!requestId || !step) {
              toast('No active approval action is assigned to you for this opportunity');
              return;
            }
            if (decision === 'Returned' && !reason.trim()) {
              toast('A reason is required to return for rework');
              return;
            }
            const kind =
              decision === 'Approved' ? 'approve' : decision === 'Rejected' ? 'reject' : 'request-changes';
            void postApprovalDecision(c.id, requestId, kind, reason)
              .then(() => {
                toast('Decision recorded');
                void liveActions?.reloadOpenCase?.();
              })
              .catch((e) => toast(e instanceof Error ? e.message : 'Decision blocked'));
            return;
          }
          toast('Approval actions are available in Live mode when you are the assigned reviewer');
        }}
      />
    );
  }

  return null;
}
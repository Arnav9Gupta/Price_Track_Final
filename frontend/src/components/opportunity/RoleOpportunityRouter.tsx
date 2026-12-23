import { findCase } from '../../preview/previewActions';
import { latest } from '../../domain/permissions';
import { useAppData } from '../../context/AppDataContext';
import { EmployeeCostRequestPage } from './EmployeeCostRequestPage';
import { PricingApprovalReviewPage } from './PricingApprovalReviewPage';
import { resolveDedicatedOpportunityView } from './resolveRoleOpportunityView';
import { submitLiveApprovalDecision } from './submitLiveApprovalDecision';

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

  if (!ui.open) return null;
  const c = findCase(db, ui.open.id);
  if (!c) return null;
  const v = c.vs.find((row) => row.n === ui.open!.v) ?? latest(c);
  const viewKind = resolveDedicatedOpportunityView(user, mode, c, liveCaseBundle ?? null, liveSessionUserId ?? null);
  if (!viewKind) return null;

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
        toast={toast}
      />
    );
  }

  if (viewKind === 'pricing_approval_review') {
    const work = ui.work;
    if (!work) {
      return (
        <div className="win role-opp-win" role="document" aria-busy="true" aria-label="Loading approval review">
          <div className="note i" style={{ margin: 24 }}>
            Loading pricing workspace for approval review…
          </div>
        </div>
      );
    }
    return (
      <PricingApprovalReviewPage
        c={c}
        v={v}
        work={work}
        user={user}
        db={db}
        mode={mode}
        liveCaseBundle={liveCaseBundle ?? null}
        sessionUserId={liveSessionUserId ?? null}
        onBack={onBack}
        onClose={closeCase}
        onSubmitDecision={async (decision, reason) => {
          if (mode !== 'live') {
            toast('Approval actions are available in Live mode when you are the assigned reviewer');
            throw new Error('Preview mode');
          }
          await submitLiveApprovalDecision(c, liveCaseBundle ?? null, liveSessionUserId ?? null, decision, reason);
          toast('Decision recorded');
          await liveActions?.reloadOpenCase?.();
        }}
      />
    );
  }

  return null;
}
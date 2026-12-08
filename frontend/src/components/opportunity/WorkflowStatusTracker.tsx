import { Fragment } from 'react';

type Step = { key: string; label: string; done: boolean; current?: boolean };

export function WorkflowStatusTracker({ steps }: { steps: Step[] }) {
  return (
    <div className="deck-workflow role-opp-workflow">
      <b className="role-opp-workflow-title">Workflow status</b>
      <div className="deck-stepper role-opp-stepper">
        {steps.map((s, i) => (
          <Fragment key={s.key}>
            {i > 0 ? (
              <span className="role-opp-step-arrow" aria-hidden>
                →
              </span>
            ) : null}
            <span className={s.done ? 'done' : s.current ? 'current' : ''}>{s.label}</span>
          </Fragment>
        ))}
      </div>
    </div>
  );
}
type Step = { key: string; label: string; done: boolean; current?: boolean };

export function WorkflowStatusTracker({ steps }: { steps: Step[] }) {
  return (
    <ol className="role-opp-tracker">
      {steps.map((s) => (
        <li key={s.key} className={s.done ? 'done' : s.current ? 'current' : ''}>
          <span className="role-opp-tracker-dot" aria-hidden />
          <span>{s.label}</span>
        </li>
      ))}
    </ol>
  );
}
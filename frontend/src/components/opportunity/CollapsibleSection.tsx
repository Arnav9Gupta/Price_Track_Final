import { useState, type ReactNode } from 'react';

export function CollapsibleSection({
  title,
  defaultOpen = true,
  children,
  id,
}: {
  title: string;
  defaultOpen?: boolean;
  children: ReactNode;
  id?: string;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <section className="role-opp-section" id={id}>
      <button type="button" className="role-opp-section-head" onClick={() => setOpen((v) => !v)} aria-expanded={open}>
        <span className="role-opp-chevron" data-open={open ? '1' : '0'} aria-hidden>
          ▾
        </span>
        <b>{title}</b>
      </button>
      {open ? <div className="role-opp-section-body">{children}</div> : null}
    </section>
  );
}
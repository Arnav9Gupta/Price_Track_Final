import { useEffect, useId, useRef, type ReactNode } from 'react';
import { esc } from '../../domain/format';

type Props = {
  open: boolean;
  title: string;
  ariaLabel?: string;
  onClose: () => void;
  children: ReactNode;
  footer: ReactNode;
  error?: string | null;
};

/** Centered workflow modal with native backdrop (Pricing Track theme). */
export function WorkflowActionModal({ open, title, ariaLabel, onClose, children, footer, error }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (open && !el.open) {
      el.showModal();
      const focusable = el.querySelector<HTMLElement>('textarea,button:not([disabled])');
      focusable?.focus();
    } else if (!open && el.open) {
      el.close();
    }
  }, [open]);

  return (
    <dialog
      ref={ref}
      className="pt-workflow-modal"
      aria-labelledby={titleId}
      aria-label={ariaLabel ?? title}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        if (e.target === ref.current) onClose();
      }}
    >
      <header className="pt-workflow-modal-head">
        <h3 id={titleId} className="pt-workflow-modal-title">
          {title}
        </h3>
        <button type="button" className="pt-workflow-modal-close btn sm" aria-label="Close" onClick={onClose}>
          ×
        </button>
      </header>
      <div className="pt-workflow-modal-body">{children}</div>
      {error ? (
        <p className="note er pt-workflow-modal-error" role="alert">
          {esc(error)}
        </p>
      ) : null}
      <footer className="pt-workflow-modal-foot">{footer}</footer>
    </dialog>
  );
}
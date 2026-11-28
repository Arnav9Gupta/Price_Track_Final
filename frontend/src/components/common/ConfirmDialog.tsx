import { useEffect, useRef } from 'react';

export type DialogButton = { label: string; value: string; className?: string };

type Props = {
  open: boolean;
  title: string;
  message: string;
  buttons: DialogButton[];
  onResolve: (value: string) => void;
  onClose: () => void;
};

export function ConfirmDialog({ open, title, message, buttons, onResolve, onClose }: Props) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (open && !el.open) {
      el.showModal();
      el.querySelector('button')?.focus();
    } else if (!open && el.open) {
      el.close();
    }
  }, [open]);

  if (!open) return <dialog id="dlg" ref={ref} />;

  return (
    <dialog
      id="dlg"
      ref={ref}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
        onResolve(buttons[0]?.value ?? 'n');
      }}
    >
      <h3 style={{ margin: '0 0 6px', fontSize: 14 }}>{title}</h3>
      <p dangerouslySetInnerHTML={{ __html: message }} />
      <div style={{ display: 'flex', gap: 6, justifyContent: 'flex-end', marginTop: 10 }}>
        {buttons.map((b) => (
          <button
            key={b.value}
            type="button"
            className={`btn ${b.className || ''}`.trim()}
            onClick={() => {
              ref.current?.close();
              onResolve(b.value);
            }}
          >
            {b.label}
          </button>
        ))}
      </div>
    </dialog>
  );
}
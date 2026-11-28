import { useEffect, useState } from 'react';

export type ToastAction = { label: string; onClick: () => void };

export function useToast() {
  const [message, setMessage] = useState('');
  const [visible, setVisible] = useState(false);
  const [action, setAction] = useState<ToastAction | null>(null);

  const toast = (msg: string, act?: ToastAction) => {
    setMessage(msg);
    setAction(act ?? null);
    setVisible(true);
  };

  useEffect(() => {
    if (!visible) return;
    const t = window.setTimeout(() => {
      setVisible(false);
      setAction(null);
    }, action ? 10000 : 2600);
    return () => window.clearTimeout(t);
  }, [visible, message, action]);

  return {
    toast,
    Toast: (
      <div id="toast" role="status" style={{ display: visible ? 'block' : 'none' }}>
        {message}
        {action && (
          <>
            {' '}
            <button type="button" className="btn sm" onClick={action.onClick}>
              {action.label}
            </button>
          </>
        )}
      </div>
    ),
  };
}
import {
  useCallback,
  useEffect,
  useId,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
} from 'react';
import { createPortal } from 'react-dom';

type SearchableSelectProps = {
  value: string;
  options: readonly string[];
  placeholder?: string;
  disabled?: boolean;
  ariaLabel: string;
  onCommit: (next: string) => void;
  className?: string;
};

export function SearchableSelect({
  value,
  options,
  placeholder = 'Select',
  disabled = false,
  ariaLabel,
  onCommit,
  className = 'ed',
}: SearchableSelectProps) {
  const listId = useId();
  const rootRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [highlight, setHighlight] = useState(0);
  const [menuRect, setMenuRect] = useState<DOMRect | null>(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return [...options];
    return options.filter((o) => o.toLowerCase().includes(q));
  }, [options, query]);

  const syncMenuRect = useCallback(() => {
    const el = rootRef.current;
    if (!el) return;
    setMenuRect(el.getBoundingClientRect());
  }, []);

  useLayoutEffect(() => {
    if (!open) return;
    syncMenuRect();
    const onScroll = () => syncMenuRect();
    window.addEventListener('scroll', onScroll, true);
    window.addEventListener('resize', onScroll);
    return () => {
      window.removeEventListener('scroll', onScroll, true);
      window.removeEventListener('resize', onScroll);
    };
  }, [open, syncMenuRect]);

  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => {
      if (rootRef.current?.contains(e.target as Node)) return;
      const menu = document.getElementById(listId);
      if (menu?.contains(e.target as Node)) return;
      setOpen(false);
      setQuery('');
    };
    document.addEventListener('mousedown', onDoc);
    return () => document.removeEventListener('mousedown', onDoc);
  }, [open, listId]);

  const commit = (opt: string) => {
    onCommit(opt);
    setOpen(false);
    setQuery('');
    setHighlight(0);
  };

  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (!open) {
        setOpen(true);
        return;
      }
      setHighlight((h) => (filtered.length ? (h + 1) % filtered.length : 0));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      if (!open) {
        setOpen(true);
        return;
      }
      setHighlight((h) => (filtered.length ? (h - 1 + filtered.length) % filtered.length : 0));
    } else if (e.key === 'Enter') {
      if (open && filtered[highlight]) {
        e.preventDefault();
        commit(filtered[highlight]);
      }
    } else if (e.key === 'Escape') {
      e.preventDefault();
      setOpen(false);
      setQuery('');
    } else if (e.key === 'Tab') {
      setOpen(false);
      setQuery('');
    }
  };

  const displayValue = open ? query : value;

  const menu =
    open && menuRect
      ? createPortal(
          <ul
            id={listId}
            className="pt-searchable-select-menu"
            role="listbox"
            style={{
              position: 'fixed',
              top: menuRect.bottom + 2,
              left: menuRect.left,
              width: menuRect.width,
              zIndex: 12000,
            }}
          >
            {filtered.length === 0 ? (
              <li className="pt-searchable-select-empty" role="option" aria-disabled>
                No matching options
              </li>
            ) : (
              filtered.map((opt, idx) => (
                <li
                  key={opt}
                  role="option"
                  aria-selected={opt === value}
                  className={idx === highlight ? 'on' : undefined}
                  onMouseDown={(ev) => {
                    ev.preventDefault();
                    commit(opt);
                  }}
                >
                  {opt}
                </li>
              ))
            )}
          </ul>,
          document.body,
        )
      : null;

  return (
    <div className="pt-searchable-select" ref={rootRef}>
      <input
        ref={inputRef}
        className={className}
        type="text"
        role="combobox"
        aria-expanded={open}
        aria-controls={listId}
        aria-label={ariaLabel}
        disabled={disabled}
        placeholder={placeholder}
        value={displayValue}
        onChange={(e) => {
          setQuery(e.target.value);
          if (!open) setOpen(true);
          setHighlight(0);
        }}
        onFocus={() => {
          setOpen(true);
          setQuery('');
        }}
        onKeyDown={onKeyDown}
      />
      <button
        type="button"
        className="pt-searchable-select-caret"
        tabIndex={-1}
        disabled={disabled}
        aria-label={`${ariaLabel} options`}
        onMouseDown={(e) => e.preventDefault()}
        onClick={() => {
          if (disabled) return;
          setOpen((v) => !v);
          if (!open) {
            setQuery('');
            inputRef.current?.focus();
          }
        }}
      >
        ▾
      </button>
      {menu}
    </div>
  );
}
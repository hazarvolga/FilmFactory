import {
  useCallback, useEffect, useId, useLayoutEffect, useRef, useState,
  type ButtonHTMLAttributes, type KeyboardEvent, type ReactNode,
} from 'react';
import { createPortal } from 'react-dom';
import { nodeText, parseSelectChildren, type SelectOption } from './selectOptions';
import { computeSelectLayout, type SelectLayout } from './selectPosition';

export type { SelectOption } from './selectOptions';

type TriggerAttrs = Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'value' | 'onChange' | 'children' | 'size' | 'type' | 'role'>;

export interface SelectProps extends TriggerAttrs {
  value: string;
  onChange: (value: string) => void;
  /** Secenekler; verilmezse `<option>`/`<optgroup>` cocuklari okunur. */
  options?: SelectOption[];
  children?: ReactNode;
  placeholder?: ReactNode;
  size?: 'sm' | 'md';
  /** Verilirse formlar icin gizli input yazilir. */
  name?: string;
}

const TYPEAHEAD_MS = 500;
const PAGE_STEP = 8;

function prefersReducedMotion(): boolean {
  try {
    return typeof window !== 'undefined' && !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
  } catch {
    return false;
  }
}

function sameLayout(a: SelectLayout | null, b: SelectLayout): boolean {
  return !!a && a.placement === b.placement && a.top === b.top && a.bottom === b.bottom
    && a.left === b.left && a.minWidth === b.minWidth && a.maxHeight === b.maxHeight;
}

function Chevron() {
  return (
    <svg className="ff-select-chevron" width="12" height="12" viewBox="0 0 12 12" aria-hidden="true" focusable="false">
      <path d="M2.5 4.5 6 8l3.5-3.5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function Check() {
  return (
    <svg className="ff-select-check" width="12" height="12" viewBox="0 0 12 12" aria-hidden="true" focusable="false">
      <path d="m2.5 6.2 2.4 2.4 4.6-5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

/**
 * Tasarima uygun acilir liste (ARIA 1.2 combobox + listbox). Yerel `<select>` yerine kullanilir:
 * her zaman ASAGI acilir, yalnizca altta yer yoksa ve ustte daha cok yer varsa yukari doner.
 */
export function Select(props: SelectProps) {
  const {
    value, onChange, options: optionsProp, children, placeholder, size = 'md', name,
    className, onKeyDown, onClick, onBlur, disabled, ...rest
  } = props;

  const uid = useId();
  const listId = `${uid}-list`;
  const optId = (i: number) => `${uid}-opt-${i}`;
  const triggerRef = useRef<HTMLButtonElement>(null);
  const popupRef = useRef<HTMLDivElement>(null);
  const bufferRef = useRef({ text: '', timer: 0 as number | undefined });

  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [layout, setLayout] = useState<SelectLayout | null>(null);
  const [host, setHost] = useState<Element | null>(null);

  const options = optionsProp ?? parseSelectChildren(children);
  const optionsRef = useRef(options);
  optionsRef.current = options;
  const selectedIndex = options.findIndex((o) => o.value === value);
  const selected = selectedIndex >= 0 ? options[selectedIndex] : undefined;

  const enabledIndexes = options.reduce<number[]>((acc, o, i) => (o.disabled ? acc : [...acc, i]), []);

  const close = useCallback((restoreFocus: boolean) => {
    setOpen(false);
    setLayout(null);
    if (restoreFocus) triggerRef.current?.focus();
  }, []);

  const openList = useCallback((startAt?: 'first' | 'last') => {
    if (disabled) return;
    const list = optionsRef.current;
    const enabled = list.reduce<number[]>((acc, o, i) => (o.disabled ? acc : [...acc, i]), []);
    const sel = list.findIndex((o) => o.value === value && !o.disabled);
    const start = startAt === 'last' ? enabled[enabled.length - 1] : startAt === 'first' ? enabled[0] : (sel >= 0 ? sel : enabled[0]);
    setActive(start ?? -1);
    setHost(triggerRef.current?.closest('dialog') ?? document.body);
    setLayout(null);
    setOpen(true);
  }, [disabled, value]);

  const reposition = useCallback(() => {
    const trigger = triggerRef.current;
    const popup = popupRef.current;
    if (!trigger || !popup) return;
    const rect = trigger.getBoundingClientRect();
    const next = computeSelectLayout({
      rect: { top: rect.top, bottom: rect.bottom, left: rect.left, width: rect.width },
      viewportWidth: window.innerWidth,
      viewportHeight: window.innerHeight,
      contentHeight: popup.scrollHeight,
      popupWidth: popup.offsetWidth,
    });
    setLayout((prev) => (sameLayout(prev, next) ? prev : next));
  }, []);

  useLayoutEffect(() => {
    if (open) reposition();
  }, [open, options.length, reposition]);

  useEffect(() => {
    if (!open) return undefined;
    const onPointerDown = (e: Event) => {
      const t = e.target as Node | null;
      if (t && (popupRef.current?.contains(t) || triggerRef.current?.contains(t))) return;
      close(false);
    };
    const onScroll = (e: Event) => {
      const t = e.target as Node | null;
      if (t && popupRef.current?.contains(t)) return;
      // Yalnizca tetikleyiciyi tasiyan kaydirma (sayfa/ata kapsayici) listeyi kapatir.
      if (t === document || t === document.documentElement || (t && t.contains?.(triggerRef.current))) close(false);
    };
    const onResize = () => reposition();
    document.addEventListener('pointerdown', onPointerDown, true);
    document.addEventListener('scroll', onScroll, true);
    window.addEventListener('resize', onResize);
    return () => {
      document.removeEventListener('pointerdown', onPointerDown, true);
      document.removeEventListener('scroll', onScroll, true);
      window.removeEventListener('resize', onResize);
    };
  }, [open, close, reposition]);

  useEffect(() => () => window.clearTimeout(bufferRef.current.timer), []);

  // Etkin satiri gorunur tut (popup icinde elle kaydirma).
  useEffect(() => {
    if (!open || active < 0) return;
    const popup = popupRef.current;
    const el = popup?.querySelector<HTMLElement>(`[id="${optId(active)}"]`);
    if (!popup || !el) return;
    if (el.offsetTop < popup.scrollTop) popup.scrollTop = el.offsetTop;
    else if (el.offsetTop + el.offsetHeight > popup.scrollTop + popup.clientHeight) {
      popup.scrollTop = el.offsetTop + el.offsetHeight - popup.clientHeight;
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, active, layout]);

  const commit = (index: number) => {
    const opt = optionsRef.current[index];
    if (!opt || opt.disabled) return;
    close(true);
    if (opt.value !== value) onChange(opt.value);
  };

  const move = (delta: number, from = active) => {
    if (!enabledIndexes.length) return;
    const pos = enabledIndexes.indexOf(from);
    const target = pos < 0
      ? (delta > 0 ? 0 : enabledIndexes.length - 1)
      : Math.min(enabledIndexes.length - 1, Math.max(0, pos + delta));
    setActive(enabledIndexes[target]);
  };

  const typeAhead = (char: string) => {
    const buf = bufferRef.current;
    window.clearTimeout(buf.timer);
    buf.text += char.toLowerCase();
    buf.timer = window.setTimeout(() => { buf.text = ''; }, TYPEAHEAD_MS);
    const list = optionsRef.current;
    const startOffset = buf.text.length === 1 ? 1 : 0;
    const from = active < 0 ? 0 : active + startOffset;
    for (let step = 0; step < list.length; step += 1) {
      const i = (from + step) % list.length;
      if (!list[i].disabled && nodeText(list[i].label).toLowerCase().startsWith(buf.text)) {
        if (!open) openList();
        setActive(i);
        return;
      }
    }
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLButtonElement>) => {
    onKeyDown?.(e);
    if (e.defaultPrevented || disabled) return;
    const key = e.key;
    const typing = bufferRef.current.text.length > 0;
    if (!open) {
      if (key === 'ArrowDown' || key === 'ArrowUp' || key === 'Enter' || (key === ' ' && !typing)) {
        e.preventDefault();
        openList();
      } else if (key === 'Home' || key === 'End') {
        e.preventDefault();
        openList(key === 'Home' ? 'first' : 'last');
      } else if (key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {
        e.preventDefault();
        typeAhead(key);
      }
      return;
    }
    switch (key) {
      case 'ArrowDown': e.preventDefault(); move(1); break;
      case 'ArrowUp': e.preventDefault(); move(-1); break;
      case 'PageDown': e.preventDefault(); move(PAGE_STEP); break;
      case 'PageUp': e.preventDefault(); move(-PAGE_STEP); break;
      case 'Home': e.preventDefault(); if (enabledIndexes.length) setActive(enabledIndexes[0]); break;
      case 'End': e.preventDefault(); if (enabledIndexes.length) setActive(enabledIndexes[enabledIndexes.length - 1]); break;
      case 'Enter': e.preventDefault(); if (active >= 0) commit(active); else close(true); break;
      case ' ':
        e.preventDefault();
        if (typing) typeAhead(' ');
        else if (active >= 0) commit(active);
        break;
      case 'Escape': e.preventDefault(); e.stopPropagation(); close(true); break;
      case 'Tab': close(false); break;
      default:
        if (key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {
          e.preventDefault();
          typeAhead(key);
        }
    }
  };

  const triggerClass = ['ff-select-trigger', size === 'sm' ? 'ff-select-trigger--sm' : '', className ?? '']
    .filter(Boolean).join(' ');

  let lastGroup: string | undefined;
  const rows: ReactNode[] = [];
  options.forEach((opt, i) => {
    if (opt.group && opt.group !== lastGroup) {
      rows.push(<div key={`g-${i}`} className="ff-select-group" role="presentation">{opt.group}</div>);
    }
    lastGroup = opt.group;
    const isSelected = i === selectedIndex;
    const text = nodeText(opt.label);
    rows.push(
      <div
        key={`${opt.value}-${i}`}
        id={optId(i)}
        role="option"
        data-value={opt.value}
        aria-selected={isSelected}
        aria-disabled={opt.disabled || undefined}
        title={text || undefined}
        className={['ff-select-option', i === active ? 'is-active' : '', isSelected ? 'is-selected' : '', opt.disabled ? 'is-disabled' : ''].filter(Boolean).join(' ')}
        onMouseMove={() => { if (!opt.disabled && active !== i) setActive(i); }}
        onClick={() => commit(i)}
      >
        <span className="ff-select-option-label">{opt.label}</span>
        {isSelected ? <Check /> : null}
      </div>,
    );
  });

  const reduced = prefersReducedMotion();
  const popupStyle = layout
    ? { left: layout.left, minWidth: layout.minWidth, maxHeight: layout.maxHeight, ...(layout.placement === 'top' ? { bottom: layout.bottom } : { top: layout.top }) }
    : { left: 0, top: 0, visibility: 'hidden' as const };

  return (
    <>
      <button
        {...rest}
        ref={triggerRef}
        data-value={value}
        type="button"
        role="combobox"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? listId : undefined}
        aria-activedescendant={open && active >= 0 ? optId(active) : undefined}
        aria-disabled={disabled || undefined}
        disabled={disabled}
        className={triggerClass}
        onClick={(e) => { onClick?.(e); if (!e.defaultPrevented) { if (open) close(false); else openList(); } }}
        onBlur={(e) => {
          onBlur?.(e);
          const next = e.relatedTarget as Node | null;
          if (open && !(next && popupRef.current?.contains(next))) close(false);
        }}
        onKeyDown={handleKeyDown}
      >
        <span className={`ff-select-value${selected ? '' : ' is-placeholder'}`}>
          {selected ? selected.label : (placeholder ?? '')}
        </span>
        <Chevron />
      </button>
      {name ? <input type="hidden" name={name} value={value} /> : null}
      {open && host
        ? createPortal(
            <div
              ref={popupRef}
              id={listId}
              role="listbox"
              aria-label={rest['aria-label']}
              aria-labelledby={rest['aria-labelledby']}
              data-placement={layout?.placement ?? 'bottom'}
              className={`ff-select-popup${reduced ? ' is-reduced-motion' : ''}`}
              style={popupStyle}
              onMouseDown={(e) => e.preventDefault()}
            >
              {rows}
            </div>,
            host,
          )
        : null}
    </>
  );
}

import { useEffect, useRef, useState } from 'react';

interface InfoTipProps {
  text: string;
  label?: string;
  /** Plain prose (field help) instead of the default monospace (model prompt text). */
  prose?: boolean;
}

/** A small "i" button; clicking it opens a popover with the text (model prompt text, or a field's help). */
export function InfoTip({ text, label = 'Modelin gördüğü İngilizce metin', prose = false }: InfoTipProps) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (!open) return undefined;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !box.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener('mousedown', close);
    document.addEventListener('keydown', close);
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('keydown', close); };
  }, [open]);
  return (
    <span className="infotip" ref={box}>
      <button type="button" className="infotip-btn" aria-label={label} aria-expanded={open} title={label} onClick={() => setOpen(!open)}>i</button>
      {open && (
        <span className="infotip-pop" role="tooltip">
          <b>{label}</b>
          <span className={prose ? undefined : 'mono'}>{text || 'Henüz yok. Türkçe metin yazılınca çevrilir.'}</span>
        </span>
      )}
    </span>
  );
}

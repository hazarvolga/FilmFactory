import { useEffect, useRef, useState } from 'react';

/** A small "i" button; clicking it opens a popover with the text (used for what the model actually sees). */
export function InfoTip({ text, label = 'Modelin gördüğü İngilizce metin' }: { text: string; label?: string }) {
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
          <span className="mono">{text || 'Henüz yok. Türkçe metin yazılınca çevrilir.'}</span>
        </span>
      )}
    </span>
  );
}

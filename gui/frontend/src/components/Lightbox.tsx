import { useCallback, useEffect, useId, useRef, useState, type KeyboardEvent, type MouseEvent, type ReactNode } from 'react';

export interface LightboxItem {
  /** Tam görsel adresi (mediaUrl ile üretilmiş). */
  src: string;
  /** Kısa açıklama: "Kilitli", "Aday 2", "sc01_sh01 · ilk kare" ... */
  caption?: string;
}

interface Props {
  items: LightboxItem[];
  start: number;
  title: string;
  onClose: () => void;
}

const ZOOM_MAX = 4;
const clampIndex = (i: number, n: number) => ((i % n) + n) % n;

/** Büyük pencerede görsel inceleme: yerel <dialog> (Esc, odak ve arka plan kilidi tarayıcıdan), ← → ile gezinme, yakınlaştırma. */
export function Lightbox({ items, start, title, onClose }: Props) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const titleId = useId();
  const [index, setIndex] = useState(() => clampIndex(start, Math.max(items.length, 1)));
  const [zoom, setZoom] = useState(1);

  useEffect(() => {
    const d = dialogRef.current;
    if (!d || d.open) return;
    if (typeof d.showModal === 'function') d.showModal();
    else d.setAttribute('open', '');
  }, []);

  const go = useCallback((delta: number) => {
    setIndex((i) => clampIndex(i + delta, items.length));
    setZoom(1);
  }, [items.length]);

  const close = () => {
    const d = dialogRef.current;
    if (d && typeof d.close === 'function' && d.open) d.close();
    else onClose();
  };

  const onKeyDown = (e: KeyboardEvent<HTMLDialogElement>) => {
    if (e.key === 'ArrowRight') { e.preventDefault(); go(1); }
    else if (e.key === 'ArrowLeft') { e.preventDefault(); go(-1); }
    else if (e.key === '+' || e.key === '=') setZoom((z) => Math.min(ZOOM_MAX, z + 1));
    else if (e.key === '-') setZoom((z) => Math.max(1, z - 1));
    else if (e.key === '0') setZoom(1);
  };

  // closedby="any" Safari'de yok: arka plana (dialog'un kendisi hedef, nokta kutunun dışında) tıklayınca kapat.
  const onDialogClick = (e: MouseEvent<HTMLDialogElement>) => {
    const d = dialogRef.current;
    if (!d || e.target !== d || 'closedBy' in HTMLDialogElement.prototype) return;
    const r = d.getBoundingClientRect();
    const icinde = r.top <= e.clientY && e.clientY <= r.bottom && r.left <= e.clientX && e.clientX <= r.right;
    if (!icinde) close();
  };

  const item = items[index];
  const many = items.length > 1;
  const closedBy = { closedby: 'any' } as Record<string, string>;
  const btn = (label: string, onClick: () => void, children: ReactNode, disabled = false) => (
    <button type="button" className="btn btn-sm" aria-label={label} title={label} onClick={onClick} disabled={disabled}>{children}</button>
  );

  return (
    <dialog ref={dialogRef} className="lightbox" aria-labelledby={titleId} onClose={onClose} onKeyDown={onKeyDown}
      onClick={onDialogClick} {...closedBy}>
      <header className="lightbox-head">
        <h1 id={titleId}>{title}</h1>
        {item?.caption && <span className="lightbox-caption">{item.caption}</span>}
        <span className="lightbox-count">{index + 1} / {items.length}</span>
        <span className="lightbox-tools">
          {btn('Uzaklaştır', () => setZoom((z) => Math.max(1, z - 1)), '−', zoom <= 1)}
          <span className="lightbox-zoom">{zoom * 100}%</span>
          {btn('Yakınlaştır', () => setZoom((z) => Math.min(ZOOM_MAX, z + 1)), '+', zoom >= ZOOM_MAX)}
          {item && <a className="btn btn-sm" href={item.src} target="_blank" rel="noopener noreferrer">Yeni sekmede aç</a>}
          <button type="button" className="btn btn-sm" aria-label="Kapat" onClick={close} autoFocus>Kapat</button>
        </span>
      </header>
      <div className="lightbox-stage">
        {many && <button type="button" className="lightbox-nav prev" aria-label="Önceki görsel" onClick={() => go(-1)}>‹</button>}
        {item && (
          <img className={`lightbox-img ${zoom > 1 ? 'zoomed' : 'fit'}`} src={item.src} alt={`${title}${item.caption ? ` · ${item.caption}` : ''}`}
            style={{ width: `${zoom * 100}%` }} onClick={() => setZoom((z) => (z > 1 ? 1 : 2))} draggable={false} />
        )}
        {many && <button type="button" className="lightbox-nav next" aria-label="Sonraki görsel" onClick={() => go(1)}>›</button>}
      </div>
    </dialog>
  );
}

/** Lightbox'ı bir bileşenden açmak için küçük kanca: `lb.open(items, start, title)` ve `{lb.node}`. */
export function useLightbox() {
  const [state, setState] = useState<{ items: LightboxItem[]; start: number; title: string } | null>(null);
  const open = useCallback((items: LightboxItem[], start: number, title: string) => {
    if (items.length) setState({ items, start, title });
  }, []);
  const node = state ? <Lightbox key={`${state.title}-${state.start}`} {...state} onClose={() => setState(null)} /> : null;
  return { open, node };
}

import { useEffect, useState } from 'react';

function sorgu(px: number): MediaQueryList | null {
  try {
    return typeof window.matchMedia === 'function' ? window.matchMedia(`(max-width: ${px - 1}px)`) : null;
  } catch {
    return null;
  }
}

/** Görünüm `px`'ten darsa true (matchMedia yoksa false). Yalnız okur. */
export function useDarEkran(px: number): boolean {
  const [dar, setDar] = useState(() => sorgu(px)?.matches ?? false);
  useEffect(() => {
    const m = sorgu(px);
    if (!m) return undefined;
    const degis = () => setDar(m.matches);
    degis();
    m.addEventListener?.('change', degis);
    return () => m.removeEventListener?.('change', degis);
  }, [px]);
  return dar;
}

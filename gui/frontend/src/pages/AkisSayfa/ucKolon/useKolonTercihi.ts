import { useCallback, useEffect, useState } from 'react';

/** 980 px altı: yan kolonlar ortanın üstüne/altına iner, varsayılan kapalı ve ayrı tercih anahtarı. */
const DAR_SORGU = '(max-width: 979px)';

type Taraf = 'sol' | 'sag';

function anahtar(taraf: Taraf, dar: boolean): string {
  return dar ? `ff.ucKolon.dar.${taraf}` : `ff.ucKolon.${taraf}`;
}

/** Geniş ekranda yalnız '0' kapalı; dar ekranda yalnız '1' açık. Depolama erişilemezse varsayılan. */
function oku(taraf: Taraf, dar: boolean): boolean {
  try {
    const d = localStorage.getItem(anahtar(taraf, dar));
    return dar ? d === '1' : d !== '0';
  } catch {
    return !dar;
  }
}

function yaz(taraf: Taraf, dar: boolean, acik: boolean): void {
  try {
    localStorage.setItem(anahtar(taraf, dar), acik ? '1' : '0');
  } catch {
    // Depolama kapalı: tercih yalnız bu oturumda geçerli.
  }
}

function darMi(): boolean {
  try {
    return typeof window.matchMedia === 'function' && window.matchMedia(DAR_SORGU).matches;
  } catch {
    return false;
  }
}

function useDarEkran(): boolean {
  const [dar, setDar] = useState(darMi);
  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return undefined;
    const mq = window.matchMedia(DAR_SORGU);
    const degisti = () => setDar(mq.matches);
    mq.addEventListener?.('change', degisti);
    return () => mq.removeEventListener?.('change', degisti);
  }, []);
  return dar;
}

export interface KolonTercihi {
  solAcik: boolean;
  sagAcik: boolean;
  solDegis: () => void;
  sagDegis: () => void;
}

/** Yan kolonların açık/kapalı tercihi (tarayıcı başına `localStorage`). */
export function useKolonTercihi(): KolonTercihi {
  const dar = useDarEkran();
  const [durum, setDurum] = useState(() => ({ dar, sol: oku('sol', dar), sag: oku('sag', dar) }));
  const guncel = durum.dar === dar ? durum : { dar, sol: oku('sol', dar), sag: oku('sag', dar) };
  if (guncel !== durum) setDurum(guncel);

  const degis = useCallback((taraf: Taraf) => {
    setDurum((d) => {
      const acik = !d[taraf];
      yaz(taraf, d.dar, acik);
      return { ...d, [taraf]: acik };
    });
  }, []);
  const solDegis = useCallback(() => degis('sol'), [degis]);
  const sagDegis = useCallback(() => degis('sag'), [degis]);
  return { solAcik: guncel.sol, sagAcik: guncel.sag, solDegis, sagDegis };
}

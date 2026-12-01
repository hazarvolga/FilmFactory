import { useCallback, useEffect, useRef, useState, type RefObject } from 'react';
import { usePlanCekmecesi, type PlanCekmecesiDurumu } from '../cekmece/usePlanCekmecesi';

/** Çekim adımının seçim anahtarı (13 adım kimliği ve kanonik adres). */
export const CEKIM_ADIMI = 'cekim';

export interface CekimSecimi { planlar: string[]; n: number }

export interface UretimDuzeni {
  cekmece: PlanCekmecesiDurumu;
  /** Çekim'in plan seçimine dışarıdan yazım; yalnız Çekim seçiliyken dolu (yeniden bağlanınca eski seçim yazılmaz). */
  cekimSecimi: CekimSecimi | undefined;
  /** Yeni seçim isteği: sayaç ref'te artar, aynı planlar tekrar istense de "değişti" sayılır. Çağıran Çekim'i aynı işleyicide seçer. */
  cekimSecimiYaz: (planlar: string[]) => void;
  /** Yan kolon eyleminden sonra (RED oyu, pickup) kolonları ve ortadaki ekranı tazelemek için yerel sayaç. */
  ekTick: number;
  tazele: () => void;
}

/**
 * Üretim adımlarının sayfa düzeyi durumu: plan çekmecesi ve Çekim plan seçimi.
 * Seçili adım değişince (menü, geri/ileri, adres) çekmece kapanır; Çekim'den çıkınca seçim temizlenir.
 */
export function useUretimDuzeni(seciliId: string | null, yedek: RefObject<HTMLElement | null>): UretimDuzeni {
  const cekmece = usePlanCekmecesi(yedek);
  const [cekimSecimi, setCekimSecimi] = useState<CekimSecimi | undefined>(undefined);
  const sayac = useRef(0);
  const oncekiSecili = useRef(seciliId);
  const [ekTick, setEkTick] = useState(0);
  const { kapat } = cekmece;

  useEffect(() => {
    if (seciliId !== CEKIM_ADIMI) setCekimSecimi((s) => (s === undefined ? s : undefined));
    if (oncekiSecili.current !== seciliId) {
      oncekiSecili.current = seciliId;
      kapat();
    }
  }, [seciliId, kapat]);

  const cekimSecimiYaz = useCallback((planlar: string[]) => {
    sayac.current += 1;
    setCekimSecimi({ planlar, n: sayac.current });
  }, []);
  const tazele = useCallback(() => setEkTick((n) => n + 1), []);

  return { cekmece, cekimSecimi, cekimSecimiYaz, ekTick, tazele };
}

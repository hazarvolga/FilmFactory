import { useEffect, useMemo, useState } from 'react';
import type { AkisSayfa } from '../../lib/akisSayfa';
import type { GuiStage } from '../../types';
import { birlesikAdimlar, ilkAcikAdim, type BirlesikAdim } from './adimModeli';

interface AdimSecimi {
  /** Birleşik liste: hazırlık adımları, sonra 8 üretim adımı. */
  adimlar: BirlesikAdim[];
  /** Etkin seçim (`BirlesikAdim.id`); veri yokken null. */
  seciliId: string | null;
  setSecili: (id: string | null) => void;
  /** İlk seçim üretim durumları için bekliyor (en çok `BEKLEME_ZAMAN_ASIMI_MS`): çalışma alanı yer tutucu gösterir. */
  secimBekliyor: boolean;
}

export const BEKLEME_ZAMAN_ASIMI_MS = 4000;

/**
 * Birleşik adım listesi ve seçim. Seçim ilk veride `ilkAcikAdim` ile sabitlenir; arka plan yenilemesi
 * onu oynatmaz. Seçili kimlik listede yoksa (ör. sunucu adımı kaldırdı) `ilkAcikAdim`a düşülür.
 * `stagesBekleniyor`: rehber bitmiş ama üretim durumları henüz gelmemişse (FilmWorkspace `state` yükleniyor)
 * sabitleme en çok 4 sn beklenir (`secimBekliyor`); o arada gösterilen seçim yine `ilkAcikAdim`dır. Yalnız seçimdir: istek göndermez.
 */
export function useAdimSecimi(slug: string, veri: AkisSayfa | null, stages: GuiStage[] | undefined, stagesBekleniyor: boolean): AdimSecimi {
  const [secili, setSecili] = useState<string | null>(null);
  useEffect(() => { setSecili(null); }, [slug]);
  const adimlar = useMemo(() => (veri ? birlesikAdimlar(veri, stages) : []), [veri, stages]);
  const gecerli = secili !== null && adimlar.some((a) => a.id === secili);
  const seciliId = gecerli ? secili : (veri ? ilkAcikAdim(adimlar, veri) : null);
  const [zamanAsimi, setZamanAsimi] = useState(false);
  useEffect(() => { setZamanAsimi(false); }, [slug]);
  const bekle = stagesBekleniyor && veri !== null && veri.simdi === null && !zamanAsimi;
  const secimBekliyor = bekle && secili === null;
  // State yüklemesi başarısız olursa seçim sonsuza dek açıkta kalmasın: süre dolunca yedek adıma sabitlenir.
  useEffect(() => {
    if (!secimBekliyor) return;
    const t = setTimeout(() => setZamanAsimi(true), BEKLEME_ZAMAN_ASIMI_MS);
    return () => clearTimeout(t);
  }, [secimBekliyor]);

  useEffect(() => {
    if (veri && secili === null && !bekle) setSecili(ilkAcikAdim(adimlar, veri));
  }, [veri, secili, adimlar, bekle]);

  return { adimlar, seciliId, setSecili, secimBekliyor };
}

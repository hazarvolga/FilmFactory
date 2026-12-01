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
}

/**
 * Birleşik adım listesi ve seçim. Seçim ilk veride `ilkAcikAdim` ile sabitlenir; arka plan yenilemesi
 * onu oynatmaz. Seçili kimlik listede yoksa (ör. sunucu adımı kaldırdı) `ilkAcikAdim`a düşülür.
 * `stagesBekleniyor`: rehber bitmiş ama üretim durumları henüz gelmemişse (FilmWorkspace `state` yükleniyor)
 * sabitleme beklenir; o arada gösterilen seçim yine `ilkAcikAdim`dır. Yalnız seçimdir: istek göndermez.
 */
export function useAdimSecimi(slug: string, veri: AkisSayfa | null, stages: GuiStage[] | undefined, stagesBekleniyor: boolean): AdimSecimi {
  const [secili, setSecili] = useState<string | null>(null);
  useEffect(() => { setSecili(null); }, [slug]);
  const adimlar = useMemo(() => (veri ? birlesikAdimlar(veri, stages) : []), [veri, stages]);
  const gecerli = secili !== null && adimlar.some((a) => a.id === secili);
  const seciliId = gecerli ? secili : (veri ? ilkAcikAdim(adimlar, veri) : null);
  const bekle = stagesBekleniyor && veri !== null && veri.simdi === null;

  useEffect(() => {
    if (veri && secili === null && !bekle) setSecili(ilkAcikAdim(adimlar, veri));
  }, [veri, secili, adimlar, bekle]);

  return { adimlar, seciliId, setSecili };
}

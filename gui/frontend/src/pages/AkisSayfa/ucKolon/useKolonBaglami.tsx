import { useState, type RefObject } from 'react';
import type { BirlesikAdim } from '../adimModeli';
import type { AltCubukHedefleri } from '../altCubukHedefleri';
import { PlanSecici } from '../cekmece/PlanSecici';
import type { UretimIcerigiProps } from '../UretimIcerigi';
import { onbellekOlustur } from './kolonOnbellegi';
import { CEKIM_ADIMI, useUretimDuzeni } from './useUretimDuzeni';

export type KolonBagi = Pick<UretimIcerigiProps, 'cekimSecimi' | 'onSec' | 'onPlan' | 'onCekimSecimi' | 'geri' | 'donus' | 'ileri' | 'planSecici' | 'ekTick' | 'asama'>;

interface BagGirdisi {
  adimlar: ReadonlyArray<BirlesikAdim>;
  adim: BirlesikAdim;
  hedefler: AltCubukHedefleri;
  sec: (id: string) => void;
}

/**
 * Üretim adımlarının sayfa düzeyi bağlantısı: kolon önbelleği, plan çekmecesi, Çekim seçimi ve üç kolona giden
 * gezinme/eylem prop'ları. Önbellek sayfa başınadır (FilmWorkspace `key={slug}` ile yeniden bağlanır).
 */
export function useKolonBaglami(seciliId: string | null, yedek: RefObject<HTMLElement | null>) {
  const duzen = useUretimDuzeni(seciliId, yedek);
  const [onbellek] = useState(onbellekOlustur);
  const { cekmece } = duzen;

  const bagla = ({ adimlar, adim, hedefler, sec }: BagGirdisi) => {
    /** Planları Çekim'in plan seçimine yazar (iş başlatmaz); Çekim'i aynı işleyicide seçer (seçim temizlenmesin). */
    const cekimdeSec = (planlar: string[]) => {
      if (!adimlar.some((a) => a.id === CEKIM_ADIMI)) return;
      duzen.cekimSecimiYaz(planlar);
      if (adim.id !== CEKIM_ADIMI) sec(CEKIM_ADIMI);
    };
    const { onceki, sonraki, donus } = hedefler;
    const kolon: KolonBagi = {
      cekimSecimi: duzen.cekimSecimi, onSec: sec, onCekimSecimi: cekimdeSec,
      geri: onceki ? { id: onceki.id, ad: onceki.ad } : null,
      donus: donus ? { id: donus.id, ad: donus.ad, sirada: donus.sirada } : null,
      ileri: sonraki ? { id: sonraki.id, ad: sonraki.ad } : null,
      onPlan: cekmece.ac, ekTick: duzen.ekTick, asama: adim.uretim?.durum,
      planSecici: (planlar: string[]) => <PlanSecici planlar={planlar} onSec={(id, acan) => cekmece.ac(id, acan, planlar)} />,
    };
    return { kolon, cekimdeSec };
  };

  return { duzen, onbellek, bagla };
}

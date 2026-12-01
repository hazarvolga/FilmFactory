import { useEffect, useState, type RefObject } from 'react';
import { kuyrukYazimiDinle, yazimDinle } from '../../../api';
import { PlanSecici } from '../cekmece/PlanSecici';
import type { Adim13 } from '../onUcAdim/adim13';
import type { Hedefler13 } from '../onUcAdim/hedefler13';
import type { UretimIcerigiProps } from '../UretimIcerigi';
import { onbellekOlustur } from './kolonOnbellegi';
import { CEKIM_ADIMI, useUretimDuzeni } from './useUretimDuzeni';

export type KolonBagi = Pick<UretimIcerigiProps, 'cekimSecimi' | 'onSec' | 'onPlan' | 'onCekimSecimi' | 'geri' | 'donus' | 'ileri' | 'planSecici' | 'ekTick' | 'asama'>;

interface BagGirdisi {
  a13: ReadonlyArray<Adim13>;
  /** Seçili 13 adım kimliği. */
  adimId: string;
  hedefler: Hedefler13;
  /** Seçim anahtarıyla (adres) seçer. */
  sec: (anahtar: string) => void;
  /** Seçili üretim adımının `gui_stages` durumu. */
  asama?: string;
}

/**
 * Üretim adımlarının sayfa düzeyi bağlantısı: kolon önbelleği, plan çekmecesi, Çekim seçimi ve üç kolona giden
 * gezinme/eylem prop'ları (13 adım sırasıyla). Önbellek sayfa başınadır (FilmWorkspace `key={slug}` ile yeniden bağlanır).
 * `seciliAnahtar`: seçim anahtarı (kanonik adres); değişince çekmece kapanır, Çekim dışında Çekim seçimi temizlenir.
 */
export function useKolonBaglami(seciliAnahtar: string | null, yedek: RefObject<HTMLElement | null>) {
  const duzen = useUretimDuzeni(seciliAnahtar, yedek);
  const [onbellek] = useState(onbellekOlustur);
  // Ortadaki ekranların film yazımları (oy, pickup, plan düzenleme) sayfa tikini oynatmaz: `apiFetch`ten geçen başarılı
  // her yazım o filmi bayat sayar, kolonlar ve çekmece sonraki çizimde (adım açılınca) yeniden çeker. GPU kuyruğu film
  // yolunda değildir: kuyruk yazımı (`/api/queue…`) yalnız `queue` kaynağını bütün filmler için bayatlar. Ham `fetch`
  // yüklemeleri (Dailies take yükleme/bölme) bunlardan geçmez; onları `useSayfa13` Dailies'ten çıkışta tazeler.
  useEffect(() => yazimDinle((s) => onbellek.bayatla(s)), [onbellek]);
  useEffect(() => kuyrukYazimiDinle(() => onbellek.kaynakBayatla('queue')), [onbellek]);
  const { cekmece } = duzen;

  const bagla = ({ a13, adimId, hedefler, sec, asama }: BagGirdisi) => {
    /** Planları Çekim'in plan seçimine yazar (iş başlatmaz); Çekim'i aynı işleyicide seçer (seçim temizlenmesin). */
    const cekimdeSec = (planlar: string[]) => {
      if (!a13.some((a) => a.id === CEKIM_ADIMI)) return;
      duzen.cekimSecimiYaz(planlar);
      if (adimId !== CEKIM_ADIMI) sec(CEKIM_ADIMI);
    };
    const kolon: KolonBagi = {
      cekimSecimi: duzen.cekimSecimi, onSec: sec, onCekimSecimi: cekimdeSec,
      geri: hedefler.onceki, donus: hedefler.donus, ileri: hedefler.sonraki,
      onPlan: cekmece.ac, ekTick: duzen.ekTick, asama,
      planSecici: (planlar: string[]) => <PlanSecici planlar={planlar} onSec={(id, acan) => cekmece.ac(id, acan, planlar)} />,
    };
    return { kolon, cekimdeSec };
  };

  return { duzen, onbellek, bagla };
}

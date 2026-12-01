import { useMemo } from 'react';
import type { AkisSayfa } from '../../../lib/akisSayfa';
import { useUretimDurum } from '../../../lib/uretimDurum';
import type { ProjectState } from '../../../types';
import { useAdimSecimi } from '../useAdimSecimi';
import { useAdresSecimi, type AdresYaz } from '../useAdres';
import { adimAnahtari, adresHedefi13, kanonikAdres13, BOLGE_ALTI } from './adres13';
import { hataliOkumada, uretimDurumuDogrula } from './udDogrula';
import { useUdTazeleme } from './useUdTazeleme';

interface Girdi {
  slug: string;
  veri: AkisSayfa | null;
  projectState: ProjectState | null | undefined;
  adres: string;
  onAdres?: AdresYaz;
  refreshTick: number;
}

/**
 * Sayfanın 13 adımlık durumu: `uretim-durum` (sayfa başına tek okuma, `refreshTick`le tazelenir; uç yoksa ya da yanıt
 * tanınmazsa null ve "bilinmiyor"), model, seçim, adres eşlemesi ve seçimi adres olarak yazan `secVeYaz`.
 */
export function useSayfa13({ slug, veri, projectState, adres, onAdres, refreshTick }: Girdi) {
  const udHam = useUretimDurum(slug, refreshTick);
  const dogru = useMemo(() => uretimDurumuDogrula(udHam.veri), [udHam.veri]);
  const udHata = udHam.hata ?? (udHam.veri !== null && dogru === null ? 'tanınmayan yanıt' : null);
  const ud = useMemo(() => hataliOkumada(dogru, udHata), [dogru, udHata]);
  // projectState === null: FilmWorkspace durumu henüz yüklüyor (undefined: hiç verilmedi).
  const secimDurumu = useAdimSecimi(slug, veri, projectState?.gui_stages, projectState === null, ud);
  const { birlesik, a13, durumlar, secim, setSecili, durumBekleniyor } = secimDurumu;
  useAdresSecimi({ slug, veri, birlesik, a13, durumlar, adres, setSecili, onAdres, bekle: durumBekleniyor });
  // Bu filme yapılan yazımdan sonra (tahta, kurgu, oy…) şerit durumları gecikmeli tek okumayla tazelenir.
  const udYenile = useUdTazeleme(slug, udHam.yenile, secim?.adim.id ?? null);

  /** Anahtarı (herhangi bir adres) kanonik biçime çevirip seçer ve yazar; `yerine` false ise geçmişe eklenir. */
  const secVeYaz = (anahtar: string, yerine: boolean) => {
    const h = veri ? adresHedefi13(anahtar, a13, birlesik, veri, durumlar) : null;
    const k = h ? kanonikAdres13(h) : anahtar;
    setSecili(k);
    onAdres?.(k, yerine);
  };
  /** Şerit tıklaması: adımın varsayılan alt sekmeli adresi. */
  const adimAnahtariOf = (id: string) => {
    const a = a13.find((x) => x.id === id);
    return a ? adimAnahtari(a) : id;
  };
  /** Hazırlık eylemlerinin (onay, kilit, kayıt) seçim kimliği: hazırlık alt adımı; bölge sekmesi ve diğerleri anahtar. */
  const eylemId = secim ? (secim.alt === BOLGE_ALTI ? BOLGE_ALTI : secim.birlesik?.hazirlik ? secim.birlesik.id : secim.anahtar) : null;
  const simdiId = veri?.simdi ? adresHedefi13(veri.simdi, a13, birlesik, veri, durumlar)?.adim ?? null : null;

  return { ...secimDurumu, ud, udHata, udYenile, secVeYaz, adimAnahtariOf, eylemId, simdiId };
}

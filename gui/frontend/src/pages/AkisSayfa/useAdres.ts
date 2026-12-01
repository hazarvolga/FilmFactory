import { useEffect, useRef } from 'react';
import type { AkisSayfa } from '../../lib/akisSayfa';
import type { BirlesikAdim } from './adimModeli';
import type { Adim13 } from './onUcAdim/adim13';
import { adresHedefi13, kanonikAdres13 } from './onUcAdim/adres13';
import type { AdimDurumu } from './onUcAdim/durum13';

/** Adresi yazar; `yerine`: geçmişe yeni kayıt eklemeden (yönlendirme, otomatik ilerleme). */
export type AdresYaz = (adres: string, yerine: boolean) => void;

interface Girdi {
  slug: string;
  veri: AkisSayfa | null;
  birlesik: ReadonlyArray<BirlesikAdim>;
  a13: ReadonlyArray<Adim13>;
  durumlar: Record<string, AdimDurumu>;
  /** Rotanın aşama parçası (`#/film/<slug>/<adres>`); şema spec §6.4, `onUcAdim/adres13.ts`. */
  adres: string;
  setSecili: (anahtar: string | null) => void;
  onAdres?: AdresYaz;
  /** Üretim durumları bekleniyor (`useAdimSecimi.durumBekleniyor`, zaman aşımı dahil). */
  bekle?: boolean;
}

/** Çözümü aşama/onay durumuna bağlı adresler: `besteci` Storyboard onaylıysa Skor, değilse Animatik (spec §6.4). */
const DURUMA_BAGLI = new Set(['besteci', 'uretim:besteci']);

/**
 * Adres değişince (ilk açılış, geri/ileri, sayfa içi bağlantı) eşleşen 13 adımı ve alt sekmeyi seçer. Her adres bir kez
 * uygulanır; arka plan yenilemesi (ve sonradan gelen `uretim-durum`) seçimi oynatmaz. Kanonik olmayan adres geçmişe
 * eklenmeden düzeltilir. İlk açılışta varsayılan adres seçime dokunmaz; sonradan varsayılana dönüşte seçim sıfırlanır.
 */
export function useAdresSecimi({ slug, veri, birlesik, a13, durumlar, adres, setSecili, onAdres, bekle = false }: Girdi): void {
  const uygulanan = useRef<string | null>(null);
  const yaz = useRef(onAdres);
  yaz.current = onAdres;
  const son = useRef({ birlesik, a13, durumlar });
  son.current = { birlesik, a13, durumlar };
  useEffect(() => { uygulanan.current = null; }, [slug]);
  useEffect(() => {
    if (!veri || a13.length === 0 || uygulanan.current === adres) return;
    // Aşamalar gelmeden çözülürse yanlış adıma düşer ve adres de yanlış düzeltilir: durumlar gelince uygulanır.
    if (bekle && DURUMA_BAGLI.has(adres)) return;
    const ilk = uygulanan.current === null;
    uygulanan.current = adres;
    const m = son.current;
    const hedef = adresHedefi13(adres, m.a13, m.birlesik, veri, m.durumlar);
    const kanonik = kanonikAdres13(hedef);
    if (hedef !== null) setSecili(kanonik);
    else if (!ilk) setSecili(null);
    if (kanonik === adres) return;
    // Düzeltilen adres geri geldiğinde yeniden uygulanmaz (seçim zaten bu adımda).
    uygulanan.current = kanonik;
    yaz.current?.(kanonik, true);
  }, [veri, a13, adres, setSecili, bekle]);
}

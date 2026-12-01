import { useEffect, useRef } from 'react';
import type { AkisSayfa } from '../../lib/akisSayfa';
import type { BirlesikAdim } from './adimModeli';
import { adresHedefi, kanonikAdres } from './adresHedefi';

/** Adresi yazar; `yerine`: geçmişe yeni kayıt eklemeden (yönlendirme, otomatik ilerleme). */
export type AdresYaz = (adres: string, yerine: boolean) => void;

interface Girdi {
  slug: string;
  veri: AkisSayfa | null;
  adimlar: ReadonlyArray<BirlesikAdim>;
  /** Rotanın aşama parçası (`#/film/<slug>/<adres>`); şema `adresHedefi.ts`te. */
  adres: string;
  setSecili: (id: string | null) => void;
  onAdres?: AdresYaz;
}

/**
 * Adres değişince (ilk açılış, geri/ileri, sayfa içi bağlantı) eşleşen adımı seçer. Her adres bir kez uygulanır;
 * arka plan yenilemesi seçimi oynatmaz. Kanonik olmayan adres geçmişe eklenmeden düzeltilir. İlk açılışta varsayılan
 * adres seçime dokunmaz (`useAdimSecimi`nin ilk açık adım kuralı geçerli); sonradan varsayılana dönüşte seçim sıfırlanır.
 */
export function useAdresSecimi({ slug, veri, adimlar, adres, setSecili, onAdres }: Girdi): void {
  const uygulanan = useRef<string | null>(null);
  const yaz = useRef(onAdres);
  yaz.current = onAdres;
  useEffect(() => { uygulanan.current = null; }, [slug]);
  useEffect(() => {
    if (!veri || adimlar.length === 0 || uygulanan.current === adres) return;
    const ilk = uygulanan.current === null;
    uygulanan.current = adres;
    const hedef = adresHedefi(adres, adimlar, veri);
    if (hedef !== null) setSecili(hedef);
    else if (!ilk) setSecili(null);
    const kanonik = kanonikAdres(hedef);
    if (kanonik === adres) return;
    // Düzeltilen adres geri geldiğinde yeniden uygulanmaz (seçim zaten bu adımda).
    uygulanan.current = kanonik;
    yaz.current?.(kanonik, true);
  }, [veri, adimlar, adres, setSecili]);
}

import { useCallback, useRef } from 'react';
import type { AkisSayfa } from '../../lib/akisSayfa';
import type { BirlesikAdim } from './adimModeli';
import type { Adim13 } from './onUcAdim/adim13';
import { kanonikAdres13, pilotHedefi13 } from './onUcAdim/adres13';
import type { AdimDurumu } from './onUcAdim/durum13';

/** Pilotun gezinme isteği; `otomatik`: iş bitince kendiliğinden (adres geçmişe eklenmez). */
export type PilotGit = (sekme: string, otomatik?: boolean) => void;

interface Girdi {
  birlesik: ReadonlyArray<BirlesikAdim>;
  a13: ReadonlyArray<Adim13>;
  durumlar: Record<string, AdimDurumu>;
  veri: AkisSayfa | null;
  notify: (msg: string) => void;
  /** Seçer ve adres yazar; `yerine` true: geçmişe eklemez. */
  secVeYaz: (anahtar: string, yerine: boolean) => void;
  yonlendirmeyiKapat: () => void;
}

/**
 * Pilotun eski sekme adı → 13 adım (spec §6.4 tablosu, `pilotHedefi13`). Tıklama adresi geçmişe ekler; iş sonrası
 * otomatik gezinme yerine yazar. Veri yüklenirken istek yok sayılır (yanlış "bulunamadı" bildirimi yok). İstek göndermez.
 * AutopilotBar iş aboneliğinden dakikalar sonra çağırabilir: kararlı sarmalayıcı hep güncel işleyiciyi çağırır.
 */
export function usePilotGezinme(g: Girdi): PilotGit {
  const ref = useRef<PilotGit>(() => undefined);
  ref.current = (sekme, otomatik = false) => {
    const { veri, a13, birlesik, durumlar } = g;
    if (!veri) return;
    const h = pilotHedefi13(sekme, a13, birlesik, veri, durumlar);
    if (h === null) { g.notify(`Pilot hedefi bu sayfada bulunamadı: ${sekme}`); return; }
    g.yonlendirmeyiKapat();
    g.secVeYaz(kanonikAdres13(h), otomatik);
  };
  return useCallback<PilotGit>((sekme, otomatik) => ref.current(sekme, otomatik), []);
}

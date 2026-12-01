import { useCallback, useRef } from 'react';
import type { AkisSayfa } from '../../lib/akisSayfa';
import type { BirlesikAdim } from './adimModeli';
import { pilotHedefi } from './pilotYonlendir';

/** Pilotun gezinme isteği; `otomatik`: iş bitince kendiliğinden (adres geçmişe eklenmez). */
export type PilotGit = (sekme: string, otomatik?: boolean) => void;

interface Girdi {
  adimlar: BirlesikAdim[];
  veri: AkisSayfa | null;
  notify: (msg: string) => void;
  /** Seçer ve adres yazar; `yerine` true: geçmişe eklemez. */
  secVeYaz: (id: string, yerine: boolean) => void;
  yonlendirmeyiKapat: () => void;
}

/**
 * Pilotun eski sekme adı → bu sayfadaki adım. Tıklama adresi geçmişe ekler; iş sonrası otomatik gezinme yerine yazar.
 * İstek göndermez. AutopilotBar iş aboneliğinden dakikalar sonra çağırabilir: kararlı sarmalayıcı hep güncel işleyiciyi çağırır.
 */
export function usePilotGezinme({ adimlar, veri, notify, secVeYaz, yonlendirmeyiKapat }: Girdi): PilotGit {
  const ref = useRef<PilotGit>(() => undefined);
  ref.current = (sekme, otomatik = false) => {
    const id = veri ? pilotHedefi(sekme, adimlar, veri) : null;
    if (id === null) { notify(`Pilot hedefi bu sayfada bulunamadı: ${sekme}`); return; }
    yonlendirmeyiKapat();
    secVeYaz(id, otomatik);
  };
  return useCallback<PilotGit>((sekme, otomatik) => ref.current(sekme, otomatik), []);
}

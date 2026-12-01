import type { AkisSayfa } from '../../lib/akisSayfa';
import { URETIM_SEKMELERI, type BirlesikAdim } from './adimModeli';

const HAZIRLIK_SEKMELERI = new Set(['brief', 'mimari']);

function hedefSekme(hedef: unknown): string | null {
  if (typeof hedef !== 'object' || hedef === null) return null;
  const sekme = (hedef as { sekme?: unknown }).sekme;
  return typeof sekme === 'string' ? sekme : null;
}

/**
 * Otomatik pilotun eski sekme adını yeni sayfadaki adım kimliğine çevirir; eşleşme yoksa null.
 * Salt hesaplamadır: istek göndermez, seçimi kendisi değiştirmez.
 */
export function pilotHedefi(sekme: string, adimlar: ReadonlyArray<BirlesikAdim>, sayfa: AkisSayfa): string | null {
  if (URETIM_SEKMELERI.some((s) => s.id === sekme)) {
    const id = `uretim:${sekme}`;
    return adimlar.some((a) => a.id === id) ? id : null;
  }
  if (HAZIRLIK_SEKMELERI.has(sekme)) {
    const adaylar = adimlar.filter((a) => a.faz === 'hazirlik' && hedefSekme(a.hazirlik?.hedef) === sekme);
    if (adaylar.length === 0) return null;
    const simdi = adaylar.find((a) => a.id === sayfa.simdi);
    return (simdi ?? adaylar.find((a) => a.hazirlik?.durum !== 'yapildi') ?? adaylar[0]).id;
  }
  if (sekme === 'akis' || sekme === 'akis2') {
    return sayfa.simdi && adimlar.some((a) => a.id === sayfa.simdi) ? sayfa.simdi : null;
  }
  return null;
}

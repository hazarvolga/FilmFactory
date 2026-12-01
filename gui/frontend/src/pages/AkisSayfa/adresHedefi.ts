import { AKIS_VARSAYILAN } from '../../hooks/useRoute';
import type { AkisSayfa } from '../../lib/akisSayfa';
import type { BirlesikAdim } from './adimModeli';
import { pilotHedefi } from './pilotYonlendir';

/**
 * Film adresi şeması: `#/film/<slug>/<adres>`. Akış tek sayfası bu adresle açılır ve adım seçimi adresi yazar.
 * - `akis2`: varsayılan adım (`ilkAcikAdim`). Eski `#/film/<slug>` ve `#/film/<slug>/akis` de buna denktir.
 * - Üretim adımı: eski sekme kimliği (`storyboard`, `besteci`, `ses`, `cekim`, `dailies`, `kurgu`, `master`, `lisans`).
 * - Hazırlık adımı: sunucunun adım kimliği (`temel`, `anlatim`, `gorsel_kurallar`, `kimlikler` ...).
 * - Eski hazırlık sekmeleri `brief` ve `mimari`: pilot eşlemesiyle o sekmenin şimdiki ya da ilk bitmemiş adımı.
 * - Bilinmeyen adres: varsayılan adım; adres `akis2` olarak düzeltilir.
 * Kanonik olmayan adres (ör. `akis`, `brief`) çözülünce geçmişe kayıt eklemeden kanonik biçime çevrilir;
 * kanonik adres yeniden çözülünce aynı adımı verir, bu yüzden yönlendirme döngüsü olmaz.
 */
export const VARSAYILAN_ADRES = AKIS_VARSAYILAN;

const VARSAYILAN_ESLERI = new Set([AKIS_VARSAYILAN, 'akis', '']);

/** Adresin seçtirdiği birleşik adım kimliği; varsayılan ya da çözülemeyen adreste null. Salt hesaplamadır. */
export function adresHedefi(adres: string, adimlar: ReadonlyArray<BirlesikAdim>, sayfa: AkisSayfa): string | null {
  if (VARSAYILAN_ESLERI.has(adres)) return null;
  if (adimlar.some((a) => a.id === adres)) return adres;
  return pilotHedefi(adres, adimlar, sayfa);
}

/** Seçili adımın adresi: `uretim:<sekme>` → `<sekme>`, hazırlık adımı → kendi kimliği. */
export function adimAdresi(id: string): string {
  return id.startsWith('uretim:') ? id.slice('uretim:'.length) : id;
}

/** Çözülen hedefin adres çubuğunda görünecek biçimi. */
export function kanonikAdres(hedef: string | null): string {
  return hedef ? adimAdresi(hedef) : VARSAYILAN_ADRES;
}

/** Kimliklerin kabul edildiği adım: gömülü araçların "Kadro ve mekânlar adımına geç" düğmelerinin amacı. */
const KIMLIK_ADIMI = 'kimlikler';

/**
 * Gömülü araçların eski `onMode` isteği (`brief` / `mimari`) → adım. `mimari` isteyenler (senaryo Kontrolleri,
 * StoryPanel) kimlik kabulüne gönderir; yoksa ve `brief` için pilot eşlemesi. Eşleşme yoksa null.
 */
export function aracHedefi(sekme: 'brief' | 'mimari', adimlar: ReadonlyArray<BirlesikAdim>, sayfa: AkisSayfa): string | null {
  if (sekme === 'mimari' && adimlar.some((a) => a.id === KIMLIK_ADIMI)) return KIMLIK_ADIMI;
  return pilotHedefi(sekme, adimlar, sayfa);
}

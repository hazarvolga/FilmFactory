import type { AdimBag, AdimEylemTanimi } from './kolonTipleri';

/**
 * Üretim adımlarının 13 adımlık modeldeki adları (spec §6.1). Müzik Faz 3'te Animatik ve Skor'a ayrılır;
 * o zamana kadar numarasız "Müzik" kalır. Hedefin kendisi her zaman sayfanın listesinden gelir.
 */
const AD13: Record<string, string> = {
  'uretim:storyboard': '5 Storyboard',
  'uretim:besteci': 'Müzik',
  'uretim:cekim': '7 Çekim',
  'uretim:dailies': '8 Dailies',
  'uretim:kurgu': '9 Kurgu',
  'uretim:ses': '11 Ses & miks',
  'uretim:master': '12 Master',
  'uretim:lisans': '13 Teslim',
};

/** Adımın kolon başlıklarında ve alt eylemde görünen adı. */
export function adimEtiketi(b: AdimBag | null): string | null {
  if (!b) return null;
  return AD13[b.id] ?? b.ad;
}

/** Engel yalnız veri okunmuş ve kesin biliniyorsa düğmeyi kapatır; `not` engel olmadan da yanında yazar. */
export interface EylemEngeli {
  devreDisi: boolean;
  neden: string | null;
}

/** "Devam → <sonraki adım>"; hedef sayfanın listesinden. Sonraki adım yoksa düğme bir şey seçmez. */
export function devamEylemi(ileri: AdimBag | null, engel: EylemEngeli = { devreDisi: false, neden: null }): AdimEylemTanimi {
  if (!ileri) return { metin: 'Son adım', tur: 'devam', hedefId: null, devreDisi: true, neden: 'Sonraki adım bulunamadı' };
  return { metin: `Devam → ${adimEtiketi(ileri)}`, tur: 'devam', hedefId: ileri.id, devreDisi: engel.devreDisi, neden: engel.neden };
}

/**
 * Sayım tabanlı engel: kaynak okunamadıysa `okunamadi` notu (engel yok), henüz yüklenmediyse hiçbir şey,
 * yüklendi ve sayı 0 ise `bos` nedeniyle devre dışı.
 */
export function sayimEngeli(yuklendi: boolean, hata: string | undefined, sayi: number, bos: string, okunamadi: string): EylemEngeli {
  if (hata) return { devreDisi: false, neden: okunamadi };
  if (!yuklendi) return { devreDisi: false, neden: null };
  return sayi === 0 ? { devreDisi: true, neden: bos } : { devreDisi: false, neden: null };
}

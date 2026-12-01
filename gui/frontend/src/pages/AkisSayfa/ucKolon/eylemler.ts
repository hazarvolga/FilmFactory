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

/** Alt eylemin yanındaki uyarı; gezinme hiçbir zaman kapanmaz (etkin "ileri" pasifleşmez, spec §4). */
export interface EylemUyarisi {
  neden: string | null;
}

const UYARISIZ_ASAMA = new Set(['tamam', 'atlandi']);

/** "Devam → <sonraki adım>"; hedef sayfanın listesinden. Sonraki adım yoksa düğme yok (durum metni). */
export function devamEylemi(ileri: AdimBag | null, uyari: EylemUyarisi = { neden: null }): AdimEylemTanimi {
  if (!ileri) return { metin: 'Son adım', tur: 'devam', hedefId: null, devreDisi: false, neden: null };
  return { metin: `Devam → ${adimEtiketi(ileri)}`, tur: 'devam', hedefId: ileri.id, devreDisi: false, neden: uyari.neden };
}

/**
 * Sayım tabanlı yumuşak uyarı: kaynak okunamadıysa `okunamadi`, henüz yüklenmediyse yok, yüklendi ve sayı 0 ise
 * "<bos> Yine de geçebilirsiniz.". Adımın `gui_stages` durumu tamam ya da atlandı ise hiç uyarı yok.
 */
export function sayimUyarisi(yuklendi: boolean, hata: string | undefined, sayi: number, bos: string, okunamadi: string, asama?: string): EylemUyarisi {
  if (asama && UYARISIZ_ASAMA.has(asama)) return { neden: null };
  if (hata) return { neden: okunamadi };
  if (!yuklendi || sayi > 0) return { neden: null };
  return { neden: `${bos}. Yine de geçebilirsiniz.` };
}

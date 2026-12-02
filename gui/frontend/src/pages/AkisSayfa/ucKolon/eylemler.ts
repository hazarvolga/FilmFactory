import type { AdimBag, AdimEylemTanimi } from './kolonTipleri';

/** Adımın kolon başlıklarında ve alt eylemde görünen adı: sayfa `AdimBag.ad`'ı 13 adım etiketiyle verir ("7 Çekim"). */
export function adimEtiketi(b: AdimBag | null): string | null {
  return b ? b.ad : null;
}

/** "Onaya git → <sonraki>": düğme onayı yazmaz, odağı ortadaki onay kutusunun not alanına taşır (R12). */
export function onayEylemi(ileri: AdimBag | null): AdimEylemTanimi {
  return { metin: ileri ? `Onaya git → ${ileri.ad}` : 'Onaya git', tur: 'onay', hedefId: ileri?.id ?? null, devreDisi: false, neden: null };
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

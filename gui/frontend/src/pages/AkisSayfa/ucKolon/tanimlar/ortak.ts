import type { EditOverview } from '../../../../types';
import type { KolonSatiri } from '../kolonTipleri';

/** Sunucu verisi beklenmedik biçimdeyse boş dizi (yan kolon asla çökmez). */
export function dizi<T>(x: T[] | null | undefined): T[] {
  return Array.isArray(x) ? x : [];
}

export function sn(x: number): string {
  return `${Number((Number.isFinite(x) ? x : 0).toFixed(1))} sn`;
}

/** Sayım satırı: n > 0 ise ok, değilse eksik ve `yok` metni. */
export function sayimSatiri(id: string, etiket: string, n: number, birim: string, yok: string, bolum?: string): KolonSatiri {
  return { id, etiket, deger: n > 0 ? `${n} ${birim}` : yok, durum: n > 0 ? 'ok' : 'eksik', bolum };
}

/** Kaynağı henüz/hiç olmayan bilgi için dürüst satır. */
export function izlenmiyor(id: string, etiket: string, neden: string, bolum?: string): KolonSatiri {
  return { id, etiket, deger: `izlenmiyor (${neden})`, durum: 'bilgi', bolum };
}

type Cikti = EditOverview['exports'][number];

/** En yeni kurgu çıktısı (mtime'a göre; yoksa listenin sonu). */
export function sonCikti(edit: EditOverview | undefined): Cikti | null {
  const liste = dizi(edit?.exports);
  if (liste.length === 0) return null;
  return [...liste].sort((a, b) => (a.mtime ?? 0) - (b.mtime ?? 0))[liste.length - 1];
}

const MIKS: Record<string, { durum: KolonSatiri['durum']; metin: string }> = {
  tamam: { durum: 'ok', metin: 'miks güncel' },
  bayat: { durum: 'uyari', metin: 'miks bayat: kurgu sonradan değişti' },
  kayitsiz: { durum: 'bilgi', metin: 'miks kaydı yok' },
};

/** Son kurgu çıktısı + miks durumu satırı; çıktı yoksa eksik. */
export function ciktiSatiri(edit: EditOverview | undefined, bolum?: string): KolonSatiri {
  const c = sonCikti(edit);
  if (!c) return { id: 'cikti', etiket: 'Kurgu çıktısı', deger: 'Çıktı yok', durum: 'eksik', bolum };
  const m = MIKS[c.miks_durum ?? ''] ?? { durum: 'bilgi' as const, metin: 'miks durumu bilinmiyor' };
  return { id: 'cikti', etiket: c.name, deger: c.miks_neden ? `${m.metin} (${c.miks_neden})` : m.metin, durum: m.durum, bolum };
}

const VARSAYILAN_FPS = 24;

/**
 * Kurgu klip sayısı ve süresi. `edit.json` klipleri `giris`/`cikis`'i KARE olarak tutar (`edit_json.fps`, yoksa 24);
 * dissolve/fade bindirmesi skill'in kuralıyla düşülür (`_ses_gecis.klip_baslari`: `gecis_sn`, önceki toplam ve klibin
 * 0.4'üyle sınırlı, bir kareden kısaysa yok). `cikis`'i olmayan klibin süresi bilinmez: `bilinmeyen` sayılır.
 */
export function kesimOzeti(edit: EditOverview | undefined): { klip: number; sure: number; bilinmeyen: number } {
  const klipler = dizi(edit?.edit_json?.klipler);
  const fps = Number(edit?.edit_json?.fps) > 0 ? Number(edit?.edit_json?.fps) : VARSAYILAN_FPS;
  let toplam = 0;
  let bilinmeyen = 0;
  klipler.forEach((k, i) => {
    if (typeof k.cikis !== 'number') { bilinmeyen += 1; return; }
    const d = Math.max(0, k.cikis - (k.giris ?? 0)) / fps;
    const g = i > 0 && (k.gecis === 'dissolve' || k.gecis === 'fade') ? Math.min(Number(k.gecis_sn) || 0, Math.min(toplam, d) * 0.4) : 0;
    toplam += d - (g >= 1 / fps ? g : 0);
  });
  return { klip: klipler.length, sure: toplam, bilinmeyen };
}

/** "21 klip · 58.5 sn" (+ süresi bilinmeyen klip notu). */
export function kesimMetni(edit: EditOverview | undefined): string {
  const k = kesimOzeti(edit);
  const ek = k.bilinmeyen ? ` (${k.bilinmeyen} klibin süresi bilinmiyor)` : '';
  return `${k.klip} klip · ${sn(k.sure)}${ek}`;
}

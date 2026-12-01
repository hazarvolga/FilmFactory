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

/** Kurgu klip sayısı ve toplam süresi. */
export function kesimOzeti(edit: EditOverview | undefined): { klip: number; sure: number } {
  const klipler = dizi(edit?.edit_json?.klipler);
  const sure = klipler.reduce((t, k) => t + Math.max(0, (k.cikis ?? 0) - (k.giris ?? 0)), 0);
  return { klip: klipler.length, sure };
}

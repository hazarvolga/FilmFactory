import type { UretimDurum } from '../../../lib/uretimDurum';

const MODLAR: ReadonlyArray<string> = ['music_first', 'picture_first'];

/**
 * Yanıtın biçimini doğrular: eski sunucu (uç yok), bozuk ya da tanınmayan yanıt null olur ("bilinmiyor");
 * böylece şerit ve kolonlar yalnız gerçek sinyalle onaylı/kilitli/eskimiş gösterir.
 */
const KILIT_DURUMLARI: Record<1 | 2, ReadonlySet<string>> = {
  1: new Set(['yok', 'otomatik', 'ok', 'bayat', 'kaldirildi']),
  2: new Set(['yok', 'ok', 'bayat', 'kaldirildi']),
};

const metinYaDaNull = (v: unknown) => v === null || v === undefined || typeof v === 'string';

/** Kilit satırı: `durum` izinli kümeden (K2'de `otomatik` yok), `not`/`zaman`/`kaynak` metin ya da null; değilse null (kapı "bilinmiyor", JSX'e metin dışı gitmez). */
function kilitDogrula(k: unknown, n: 1 | 2): UretimDurum['kilit_1'] {
  if (typeof k !== 'object' || k === null) return null;
  const o = k as Record<string, unknown>;
  if (typeof o.durum !== 'string' || !KILIT_DURUMLARI[n].has(o.durum) || !metinYaDaNull(o.not) || !metinYaDaNull(o.zaman) || !metinYaDaNull(o.kaynak)) return null;
  return { durum: o.durum as never, not: (o.not as string | undefined) ?? null, zaman: (o.zaman as string | undefined) ?? null, kaynak: (o.kaynak as never) ?? null };
}

export function uretimDurumuDogrula(x: unknown): UretimDurum | null {
  if (typeof x !== 'object' || x === null) return null;
  const o = x as Partial<UretimDurum>;
  if (typeof o.muzik_modu !== 'string' || !MODLAR.includes(o.muzik_modu) || !Array.isArray(o.hatalar)) return null;
  return { ...(o as UretimDurum), kilit_1: kilitDogrula(o.kilit_1, 1), kilit_2: kilitDogrula(o.kilit_2, 2) as UretimDurum['kilit_2'] };
}

/**
 * Okuma hatasında son bilinen veri durur ama kilitler bilinmiyor sayılır: şerit K1/K2 "bilinmiyor", kapı yazma
 * sunmaz, alt eylem düz "Devam →" olur (fail-closed). Diğer sinyaller son bilinen haliyle kalır.
 */
export function hataliOkumada(ud: UretimDurum | null, hata: string | null): UretimDurum | null {
  return ud && hata ? { ...ud, kilit_1: null, kilit_2: null } : ud;
}

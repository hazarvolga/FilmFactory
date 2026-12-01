import type { UretimDurum } from '../../../lib/uretimDurum';

const MODLAR: ReadonlyArray<string> = ['music_first', 'picture_first'];

/**
 * Yanıtın biçimini doğrular: eski sunucu (uç yok), bozuk ya da tanınmayan yanıt null olur ("bilinmiyor");
 * böylece şerit ve kolonlar yalnız gerçek sinyalle onaylı/kilitli/eskimiş gösterir.
 */
export function uretimDurumuDogrula(x: unknown): UretimDurum | null {
  if (typeof x !== 'object' || x === null) return null;
  const o = x as Partial<UretimDurum>;
  if (typeof o.muzik_modu !== 'string' || !MODLAR.includes(o.muzik_modu) || !Array.isArray(o.hatalar)) return null;
  return o as UretimDurum;
}

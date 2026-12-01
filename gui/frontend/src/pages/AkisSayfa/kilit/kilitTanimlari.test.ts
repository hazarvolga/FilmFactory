import { describe, expect, it } from 'vitest';
import type { UretimDurum } from '../../../lib/uretimDurum';
import { kayitAyrintisi, kayitDurumu } from './kilitTanimlari';

const ud = (k: unknown) => ({ kilit_1: k, kilit_2: k }) as unknown as UretimDurum;
const k = (durum: string) => ({ durum, zaman: null, not: null, kaynak: null });

describe('kayitDurumu', () => {
  it.each([
    ['yok', 'yok (onay verilmedi)', true, false],
    ['otomatik', 'otomatik (pilot önerisi)', true, true],
    ['ok', 'onaylı, kilitli', false, true],
    ['bayat', 'bayat (içerik kilitten sonra değişti)', true, true],
    ['kaldirildi', 'kaldırıldı', true, false],
  ])('%s → "%s", ver=%s, kaldır=%s', (durum, etiket, ver, kaldir) => {
    expect(kayitDurumu(1, ud(k(durum)))).toMatchObject({ etiket, verilebilir: ver, kaldirilabilir: kaldir });
  });

  it('ud yok, alan null ya da tanınmayan durum: bilinmiyor, hiçbir düğme (fail-closed)', () => {
    for (const x of [null, ud(null), ud(k('xyz')), ud('bozuk')]) {
      expect(kayitDurumu(2, x as UretimDurum | null)).toEqual({ kayit: null, etiket: 'bilinmiyor', verilebilir: false, kaldirilabilir: false });
    }
  });

  it('kayıt ayrıntısı kaynak ve zamanı Türkçe birleştirir', () => {
    expect(kayitAyrintisi({ durum: 'ok', zaman: 'z', not: null, kaynak: 'yonetmen' })).toBe('yönetmen · z');
    expect(kayitAyrintisi({ durum: 'yok', zaman: null, not: null, kaynak: null })).toBeNull();
    expect(kayitAyrintisi(null)).toBeNull();
  });
});

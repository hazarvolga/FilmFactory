import { describe, expect, it } from 'vitest';
import { udYap } from './testVerisi';
import { hataliOkumada, uretimDurumuDogrula } from './udDogrula';

describe('uretimDurumuDogrula', () => {
  it('geçerli yanıt aynı içerikle döner', () => {
    const u = udYap();
    expect(uretimDurumuDogrula(u)).toEqual(u);
  });
  it.each([[null], [undefined], ['metin'], [{}], [{ adimlar: [], simdi: 'x' }], [{ muzik_modu: 'baska', hatalar: [] }], [{ muzik_modu: 'music_first' }]])(
    'tanınmayan yanıt null (bilinmiyor): %j', (x) => {
      expect(uretimDurumuDogrula(x)).toBeNull();
    });
  it.each([
    [{ durum: 'ok', zaman: null, not: { metin: 'x' }, kaynak: 'yonetmen' }],
    [{ durum: 'ok', zaman: 5, not: null, kaynak: null }],
    [{ durum: 'ok', zaman: null, not: null, kaynak: ['yonetmen'] }],
    [{ durum: 3, zaman: null, not: null, kaynak: null }],
    ['bozuk'],
  ])('bozuk kilit satırı (metin dışı not/zaman/kaynak) bilinmiyor sayılır: %j', (k) => {
    const sonuc = uretimDurumuDogrula({ ...udYap(), kilit_1: k, kilit_2: k });
    expect(sonuc?.kilit_1).toBeNull();
    expect(sonuc?.kilit_2).toBeNull();
  });
  it('izinli küme dışı durum (K2\'de otomatik dahil) kilidi bilinmiyor yapar', () => {
    const s1 = uretimDurumuDogrula({ ...udYap(), kilit_1: { durum: 'acik', zaman: null, not: null, kaynak: null }, kilit_2: { durum: 'otomatik', zaman: null, not: null, kaynak: null } });
    expect(s1?.kilit_1).toBeNull();
    expect(s1?.kilit_2).toBeNull();
    expect(uretimDurumuDogrula({ ...udYap(), kilit_1: { durum: 'otomatik', zaman: null, not: null, kaynak: 'otomatik' } })?.kilit_1?.durum).toBe('otomatik');
  });

  it('eksik not/zaman/kaynak null olur', () => {
    expect(uretimDurumuDogrula({ ...udYap(), kilit_1: { durum: 'yok' } })?.kilit_1).toEqual({ durum: 'yok', zaman: null, not: null, kaynak: null });
  });
});

describe('hataliOkumada', () => {
  it('okuma hatasında kilitler bilinmiyor (null), diğer sinyaller son bilinen; hata yoksa aynen', () => {
    const u = udYap({ tahta_sayisi: 3 });
    expect(hataliOkumada(u, 'ağ yok')).toMatchObject({ kilit_1: null, kilit_2: null, tahta_sayisi: 3 });
    expect(hataliOkumada(u, null)).toBe(u);
    expect(hataliOkumada(null, 'x')).toBeNull();
  });
});

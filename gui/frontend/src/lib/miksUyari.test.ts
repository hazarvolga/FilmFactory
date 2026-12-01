import { describe, expect, it } from 'vitest';
import { miksUyari } from './miksUyari';

describe('miksUyari', () => {
  it('eşleşen miks için uyarı vermez', () => {
    expect(miksUyari({ miks_durum: 'tamam' })).toBeNull();
    expect(miksUyari(undefined)).toBeNull();
    expect(miksUyari({})).toBeNull();
  });
  it('bayat miksi nedeniyle birlikte uyarır', () => {
    expect(miksUyari({ miks_durum: 'bayat', miks_neden: 'edit.json miksten sonra degismis' }))
      .toBe('Bu çıktı mevcut kurguya ait değil: edit.json miksten sonra degismis');
  });
  it('kayıtsız çıktıyı kanıtlanamıyor diye uyarır', () => {
    expect(miksUyari({ miks_durum: 'kayitsiz' })).toMatch(/kanıtlanamıyor/);
  });
});

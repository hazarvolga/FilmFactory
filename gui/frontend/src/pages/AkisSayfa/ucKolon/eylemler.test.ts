import { describe, expect, it } from 'vitest';
import { adimEtiketi, devamEylemi, onayEylemi, sayimUyarisi } from './eylemler';

describe('eylemler', () => {
  it('ad sayfanın verdiği 13 adım etiketidir (sabit tablo yok)', () => {
    expect(adimEtiketi({ id: 'dailies', ad: '8 Dailies' })).toBe('8 Dailies');
    expect(adimEtiketi({ id: 'uretim:dailies', ad: 'Dailies' })).toBe('Dailies');
    expect(adimEtiketi({ id: 'kilit-1', ad: 'KİLİT 1' })).toBe('KİLİT 1');
    expect(adimEtiketi(null)).toBeNull();
  });

  it('onayEylemi: tür onay, metin "Onaya git → <N Ad>", hedef sonraki adım, kapanmaz', () => {
    expect(onayEylemi({ id: 'gorsel_kurallar', ad: '3 Look' })).toEqual({ metin: 'Onaya git → 3 Look', tur: 'onay', hedefId: 'gorsel_kurallar', devreDisi: false, neden: null });
    expect(onayEylemi(null)).toMatchObject({ metin: 'Onaya git', hedefId: null, devreDisi: false });
  });

  it('devamEylemi hedefi sayfa listesinden alır; sonraki yoksa hedef yok', () => {
    expect(devamEylemi({ id: 'kurgu', ad: '9 Kurgu' })).toEqual({ metin: 'Devam → 9 Kurgu', tur: 'devam', hedefId: 'kurgu', devreDisi: false, neden: null });
    expect(devamEylemi(null).hedefId).toBeNull();
  });

  it('sayimUyarisi: hiçbir zaman kapatmaz; bilinmiyorsa uyarı yok, hata notu, kesin 0 yumuşak uyarı; tamam/atlandı iken yok', () => {
    expect(sayimUyarisi(false, undefined, 0, 'Yok', 'okunamadı')).toEqual({ neden: null });
    expect(sayimUyarisi(false, 'x', 0, 'Yok', 'okunamadı')).toEqual({ neden: 'okunamadı' });
    expect(sayimUyarisi(true, undefined, 0, 'Yok', 'okunamadı')).toEqual({ neden: 'Yok. Yine de geçebilirsiniz.' });
    expect(sayimUyarisi(true, undefined, 2, 'Yok', 'okunamadı')).toEqual({ neden: null });
    expect(sayimUyarisi(true, undefined, 0, 'Yok', 'okunamadı', 'tamam')).toEqual({ neden: null });
    expect(sayimUyarisi(true, undefined, 0, 'Yok', 'okunamadı', 'atlandi')).toEqual({ neden: null });
    expect(devamEylemi({ id: 'a', ad: 'A' }, { neden: 'x' }).devreDisi).toBe(false);
  });
});

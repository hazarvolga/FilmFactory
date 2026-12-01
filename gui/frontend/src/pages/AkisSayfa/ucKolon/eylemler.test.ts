import { describe, expect, it } from 'vitest';
import { adimEtiketi, devamEylemi, sayimUyarisi } from './eylemler';

describe('eylemler', () => {
  it('13 adımlık ad; bilinmeyen adımda kendi adı', () => {
    expect(adimEtiketi({ id: 'uretim:dailies', ad: 'Dailies' })).toBe('8 Dailies');
    expect(adimEtiketi({ id: 'temel', ad: 'Temel bilgiler' })).toBe('Temel bilgiler');
    expect(adimEtiketi(null)).toBeNull();
  });

  it('devamEylemi hedefi sayfa listesinden alır; sonraki yoksa hedef yok', () => {
    expect(devamEylemi({ id: 'uretim:kurgu', ad: 'Kurgu' })).toEqual({ metin: 'Devam → 9 Kurgu', tur: 'devam', hedefId: 'uretim:kurgu', devreDisi: false, neden: null });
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

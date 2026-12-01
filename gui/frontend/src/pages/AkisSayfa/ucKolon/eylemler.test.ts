import { describe, expect, it } from 'vitest';
import { adimEtiketi, devamEylemi, sayimEngeli } from './eylemler';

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

  it('sayimEngeli: bilinmiyorsa engel yok, hata notu, kesin 0 engel', () => {
    expect(sayimEngeli(false, undefined, 0, 'yok', 'okunamadı')).toEqual({ devreDisi: false, neden: null });
    expect(sayimEngeli(false, 'x', 0, 'yok', 'okunamadı')).toEqual({ devreDisi: false, neden: 'okunamadı' });
    expect(sayimEngeli(true, undefined, 0, 'yok', 'okunamadı')).toEqual({ devreDisi: true, neden: 'yok' });
    expect(sayimEngeli(true, undefined, 2, 'yok', 'okunamadı')).toEqual({ devreDisi: false, neden: null });
  });
});

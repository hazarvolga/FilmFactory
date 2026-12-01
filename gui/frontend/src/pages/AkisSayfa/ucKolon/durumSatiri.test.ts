import { describe, expect, it } from 'vitest';
import { durumYap } from '../onUcAdim/durumTipleri';
import { durumSatiri } from './durumSatiri';

describe('durumSatiri (sol kolonda adımın kendi durumu)', () => {
  it('kilitten eskimiş: neden ve kapıya "Git"', () => {
    expect(durumSatiri(durumYap('eskimis', 'eskimiş', 'KİLİT 2 eskidi: kesim kilitten sonra değişti', false)))
      .toMatchObject({ etiket: 'Eskimiş · KİLİT 2', deger: 'KİLİT 2 eskidi: kesim kilitten sonra değişti', durum: 'uyari', adimId: 'kilit-2' });
  });

  it('kendi sinyaliyle eskimiş (miks bayat): kapı bağlantısı yok', () => {
    expect(durumSatiri(durumYap('eskimis', 'eskimiş', 'miks bayat: kurgu sonradan değişti'))).toMatchObject({ etiket: 'Eskimiş', adimId: undefined });
  });

  it('kendi eskimişliği izlenmeyen adım "izlenmiyor" der; diğerlerinde satır yok', () => {
    expect(durumSatiri(durumYap('onayli', 'tamam', null, true))).toMatchObject({ deger: 'izlenmiyor (bu adımın kendi sinyali yok)', durum: 'bilgi' });
    expect(durumSatiri(durumYap('onayli', 'tamam'))).toBeNull();
    expect(durumSatiri(null)).toBeNull();
  });
});

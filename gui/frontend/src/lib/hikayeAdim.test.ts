import { describe, expect, it } from 'vitest';
import { hikayeAdimlari, siradakiHikaye } from './hikayeAdim';
import type { Story } from './story';

function hikaye(parca: Partial<Story> & { sahne?: number; senaryoDurum?: Story['senaryo']['durum']; tur?: 'plan_listesi' | 'fikir' }): Story {
  const { sahne = 0, senaryoDurum = 'yok', tur = 'fikir', ...geri } = parca;
  return {
    anlatim: { var: true, karakter: 100 },
    anlatim_tur: { tur, otomatik: true, kanit: { kelime: 1, pik_satir: 0, kimlikli: 0, slugline: 0 } },
    sinopsis: { durum: 'yok', model: '', zaman: '', onay: null, karakter: 0 },
    senaryo: { durum: senaryoDurum, sahne, detayli: sahne, model: '', zaman: '', onay: null, kaynak: '' },
    sinopsis_metin: '', sahneler: [], yeni_oneriler: [], ...geri,
  };
}

describe('siradakiHikaye', () => {
  it('hikâye durumu bilinmiyorsa eski davranış: görsel sürekliliğe geç', () => {
    expect(siradakiHikaye(null, true).eylem).toBe('mimari');
  });

  it('anlatım yoksa anlatıma yönlendirir', () => {
    const s = hikaye({ anlatim: { var: false, karakter: 0 } });
    expect(siradakiHikaye(s, false)).toMatchObject({ eylem: 'anlatim' });
  });

  it('plan listesi sahnelere çevrilmediyse çevirmeyi önerir', () => {
    const r = siradakiHikaye(hikaye({ tur: 'plan_listesi', sahne: 0 }), true);
    expect(r.eylem).toBe('sinopsis');
    expect(r.cumle).toContain('Plan listeniz');
  });

  it('senaryo onaysızsa sahne sayısıyla senaryoyu incelemeyi önerir', () => {
    const r = siradakiHikaye(hikaye({ sahne: 17, senaryoDurum: 'taslak' }), true);
    expect(r).toMatchObject({ eylem: 'senaryo', etiket: 'Senaryoyu incele' });
    expect(r.cumle).toContain('17 sahne');
  });

  it('senaryo onaylıysa görsel sürekliliğe geçmeyi önerir', () => {
    expect(siradakiHikaye(hikaye({ sahne: 17, senaryoDurum: 'onayli' }), true)).toMatchObject({ eylem: 'mimari', etiket: 'Görsel sürekliliğe geç' });
  });
});

describe('hikayeAdimlari bağlantı notu', () => {
  it('bağlantı adımı kontroller sekmesine işaret eder', () => {
    const son = hikayeAdimlari(hikaye({ sahne: 3 }), true).at(-1);
    expect(son?.not).toBe('Kontroller sekmesinde');
  });
});

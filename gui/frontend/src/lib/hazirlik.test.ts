import { describe, expect, it } from 'vitest';
import { hazirlikOzetMetni, planChipleri, type Hazirlik, type PlanHazirlik } from './hazirlik';

const plan = (ek: Partial<PlanHazirlik> = {}): PlanHazirlik => ({
  id: 'sc01_sh01', baslik: 'Galata', sure: { sn: 4, varsayilan: true }, kimlik: { mekan: false, saat: false, kisi: false },
  isik: false, kamera: 'taslak', ses: false, niyet: false, ...ek,
});

describe('hazırlık metinleri', () => {
  it('özet cümlesi eksikleri sayılarla söyler', () => {
    const h: Hazirlik = {
      planlar: [plan()], film_kilitleri_sablon: true, olcek: null,
      ozet: { toplam: 17, mekan: 0, saat: 0, kisi: 0, isik: 0, ses: 0, niyet: 0, kamera_taslak: 17, sure_varsayilan: 16 },
    };
    expect(hazirlikOzetMetni(h)).toBe('Hazırlık: mekân 0/17 · saat 0/17 · ışık 0/17 · kamera taslak 17/17 · süre varsayılan 16/17 · niyet kartı 0/17');
  });

  it('plan çipleri her alanı tamam ya da eksik olarak işaretler', () => {
    const c = planChipleri(plan({ kimlik: { mekan: true, saat: false, kisi: true }, kamera: 'belirlendi', sure: { sn: 3.75, varsayilan: false } }));
    expect(c.find((x) => x.ad === 'Mekân')?.tamam).toBe(true);
    expect(c.find((x) => x.ad === 'Saat')?.tamam).toBe(false);
    expect(c.find((x) => x.ad === 'Kamera')?.etiket).toBe('Kamera belirlendi');
    expect(c.find((x) => x.ad === 'Süre')?.etiket).toBe('3,75 sn');
  });

  it('varsayılan süre ve taslak kamera tamam sayılmaz', () => {
    const c = planChipleri(plan());
    expect(c.find((x) => x.ad === 'Süre')).toMatchObject({ tamam: false, etiket: '4 sn varsayılan' });
    expect(c.find((x) => x.ad === 'Kamera')).toMatchObject({ tamam: false, etiket: 'Kamera taslak' });
  });
});

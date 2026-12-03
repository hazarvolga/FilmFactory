import { describe, expect, it } from 'vitest';
import type { OmurgaAdim } from './api';
import { durumSatiri, ekranOzeti } from './ekranlar';

const EKRANLAR: Record<string, string> = {
  '1': 'Başlangıç',
  '2': 'Hikâye',
  '3': 'Look',
  '4': 'Kimlikler',
  '5': 'Storyboard',
  '6': 'Animatik',
  '7': 'Çekim',
  '8': 'Dailies',
  '9': 'Kurgu',
  '10': 'Skor ve ses',
  '11': 'Master',
  '12': 'Teslim',
};

const ADIM_TANIMLARI: [string, string, number][] = [
  ['temel', 'Temel bilgiler', 1],
  ['bolge_lisans', 'Bölge ve lisans', 1],
  ['anlatim', 'Brief', 2],
  ['sinopsis', 'Sinopsis', 2],
  ['sahneler', 'Sahneler', 2],
  ['senaryo_gecis1', 'Senaryo (1. geçiş)', 2],
  ['look_oneri', 'Look önerisi', 3],
  ['look_tutarlilik', 'Look tutarlılığı', 3],
  ['sureklilik', 'Süreklilik kimlikleri', 4],
  ['kaynaklar', 'Gerçek kaynaklar', 4],
  ['gercek_boy', 'Gerçek boyut', 4],
  ['referanslar', 'Referans görselleri', 4],
  ['senaryo_gecis2', 'Senaryo (2. geçiş)', 4],
  ['baglanti', 'Bağlantı denetimi', 4],
  ['karar_a', 'Karar A: hikâye, look ve kimlikler', 4],
  ['plan_taslagi', 'Plan taslağı', 5],
  ['motor_secimi', 'Motor seçimi', 5],
  ['niyet', 'Niyet kartları', 5],
  ['keyframes', "Keyframe'ler", 5],
  ['goz_denetimi', 'Göz denetimi', 5],
  ['storyboard_tahta', 'Storyboard tahtası', 5],
  ['animatik', 'Animatik', 6],
  ['ses_taslagi', 'Ses taslağı', 6],
  ['k1', 'K1: storyboard kilidi', 6],
  ['cekim', 'Çekim', 7],
  ['take_qc', 'Take kalite denetimi', 7],
  ['dailies', 'Dailies ve take seçimi', 8],
  ['kurgu', 'Kurgu', 9],
  ['kesilemez_an', 'Kesilemez anlar', 9],
  ['k2', 'K2: kurgu kilidi', 9],
  ['muzik', 'Müzik', 10],
  ['sfx', 'Efekt ve ortam', 10],
  ['miks', 'Miks', 10],
  ['master', 'Master', 11],
  ['master_olcum', 'Master ölçümü', 11],
  ['k3', 'K3: teslim onayı', 12],
  ['lisans_raporu', 'Lisans raporu', 12],
];

function adimListesi(simdikiId: string | null): OmurgaAdim[] {
  const simdiIdx = simdikiId
    ? ADIM_TANIMLARI.findIndex(([id]) => id === simdikiId)
    : ADIM_TANIMLARI.length;
  return ADIM_TANIMLARI.map(([id, ad, ekran], i) => ({
    id,
    ad,
    ekran,
    durum:
      i < simdiIdx
        ? i % 3 === 0
          ? 'onayli'
          : i % 3 === 1
            ? 'gecti'
            : 'uygulanmaz'
        : i === simdiIdx
          ? 'calisiyor'
          : 'bekliyor',
  }));
}

describe('ekranOzeti', () => {
  it('37 adımlık listede simdiki="keyframes" için ekran durumlarını ve gerçek oranı hesaplar', () => {
    const adimlar = adimListesi('keyframes');
    const ozet = ekranOzeti(adimlar, EKRANLAR, 'keyframes');

    expect(ozet).toHaveLength(12);
    for (let no = 1; no <= 4; no++) {
      expect(ozet[no - 1].durum).toBe('bitti');
      expect(ozet[no - 1].oran).toBe(1);
      expect(ozet[no - 1].neden).toBeNull();
    }

    // Ekran 5 (Storyboard): 6 adımın 3'ü tamamlanmış -> 3/6 = 0.5
    expect(ozet[4].no).toBe(5);
    expect(ozet[4].ad).toBe('Storyboard');
    expect(ozet[4].durum).toBe('simdi');
    expect(ozet[4].oran).toBeCloseTo(3 / 6);
    expect(ozet[4].neden).toBeNull();

    for (let no = 6; no <= 12; no++) {
      expect(ozet[no - 1].durum).toBe('gelecek');
      expect(ozet[no - 1].oran).toBe(0);
      expect(ozet[no - 1].neden).toBe('Pilot şu an Storyboard ekranında; açıp inceleyebilirsiniz');
    }
  });

  it('simdiki null ve hepsi bitmişse tüm 12 ekran bitti olur', () => {
    const adimlar = adimListesi(null);
    const ozet = ekranOzeti(adimlar, EKRANLAR, null);

    expect(ozet).toHaveLength(12);
    expect(ozet.every((e) => e.durum === 'bitti' && e.oran === 1)).toBe(true);
  });
});

describe('durumSatiri', () => {
  it('pilotun ekranından başka bir ekran açıksa önce açık ekranı, sonra pilotun adımını söyler', () => {
    const adimlar = adimListesi('keyframes');

    expect(durumSatiri(adimlar, EKRANLAR, 'keyframes', null, 9)).toBe(
      `${EKRANLAR['9']} açık · Pilot: Storyboard, adım 19 / 37: Keyframe'ler`,
    );
    expect(durumSatiri(adimlar, EKRANLAR, 'keyframes', null, 5)).toBe(
      "Ekran 5 / 12: Storyboard. Adım 19 / 37: Keyframe'ler",
    );
  });

  it('pilot boştayken açık ekranın adını verir', () => {
    expect(durumSatiri([], EKRANLAR, null, null, 3)).toBe(`${EKRANLAR['3']} açık`);
  });

  it('aktif adımda ve geçmiş ekran açıkken tam metni üretir', () => {
    const adimlar = adimListesi('keyframes');

    expect(durumSatiri(adimlar, EKRANLAR, 'keyframes', null)).toBe(
      "Ekran 5 / 12: Storyboard. Adım 19 / 37: Keyframe'ler",
    );

    expect(durumSatiri(adimlar, EKRANLAR, 'keyframes', 2)).toBe(
      'Ekran 2: Hikâye (geçmiş). Pilot duraklatıldı, adım 19 / 37 bekliyor.',
    );
  });
});

describe('ekranlariBirlestir', () => {
  it('Look ve Kimlikler ekranlarını Hikâye içine alır, kalan ekranları sıkıştırır', async () => {
    const { ekranlariBirlestir } = await import('./ekranlar');
    const adimlar = [
      ['temel', 1], ['sinopsis', 2], ['look_oneri', 3], ['sureklilik', 4], ['plan_taslagi', 5], ['lisans_raporu', 12],
    ].map(([id, ekran]) => ({ id: String(id), ad: String(id), durum: 'bekliyor', ekran: Number(ekran) }));
    const sonuc = ekranlariBirlestir({ adimlar, ekranlar: EKRANLAR });
    expect(sonuc.ekranlar).toEqual({
      '1': 'Başlangıç', '2': 'Hikâye', '3': 'Storyboard', '4': 'Animatik', '5': 'Çekim', '6': 'Dailies',
      '7': 'Kurgu', '8': 'Skor ve ses', '9': 'Master', '10': 'Teslim',
    });
    expect(sonuc.adimlar.map((a) => a.ekran)).toEqual([1, 2, 2, 2, 3, 10]);
    expect(adimlar[2].ekran).toBe(3);
  });
});

describe('ekranlariBirlestir · kısmi ekran listesi', () => {
  it('Look/Kimlikler yoksa ya da yalnız Hikâye varsa numaralara dokunmaz', async () => {
    const { ekranlariBirlestir } = await import('./ekranlar');
    const adimlar = [{ id: 'sinopsis', ad: 's', durum: 'bekliyor', ekran: 2 }];
    expect(ekranlariBirlestir({ adimlar, ekranlar: { '2': 'Hikâye' } }))
      .toEqual({ adimlar, ekranlar: { '2': 'Hikâye' } });
  });
});

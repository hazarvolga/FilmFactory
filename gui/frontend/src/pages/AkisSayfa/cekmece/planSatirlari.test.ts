import { describe, expect, it } from 'vitest';
import type { DailiesData, EditOverview, IntentOverview, PickupListesi, StoryboardData } from '../../../types';
import { planSatirlari } from './planSatirlari';
import type { KolonVerisi } from '../ucKolon/useKolonVerisi';

const VERI: KolonVerisi = {
  storyboard: { shots: [{ id: 'sc01_sh01', keyframe: 'k.png', engine: 'h3' }, { id: 'sc01_sh02', keyframe: null, engine: 'kod' }] } as unknown as StoryboardData,
  approvals: { keyframe: { sc01_sh01: 'ok' } } as never,
  intent: { shots: [{ id: 'sc01_sh01', state: 'ok' }] } as unknown as IntentOverview,
  dailies: {
    groups: [{ shot_id: 'sc01_sh01', selected_take: 'sc01_sh01_t2', takes: [
      { take: 'sc01_sh01_t1', karar: 'RED' }, { take: 'sc01_sh01_t2', karar: 'SECILDI' }, { take: 'sc01_sh01_t3', karar: 'YEDEK' },
    ] }],
  } as unknown as DailiesData,
  edit: { edit_json: { klipler: [{ shot: 'sc01_sh01', take: 'sc01_sh01_t2' }] }, exports: [] } as unknown as EditOverview,
  pickup: { pickups: [{ pickup_id: 'p1', kaynak_shot: 'sc01_sh01', coverage_turu: 'insert', gerekce: '', oncelik: 'onemli', hedef_sure_s: 3, durum: 'acik' }],
    gecerli_durumlar: [], gecerli_coverage_turleri: [], gecerli_oncelikler: [] } as PickupListesi,
};

describe('planSatirlari', () => {
  it('spec §11 sırası ve durumları', () => {
    const s = planSatirlari('sc01_sh01', VERI);
    expect(s.map((x) => x.adimAd)).toEqual(['5 Storyboard', '6 Animatik', 'KİLİT 1', '7 Çekim', '8 Dailies', '9 Kurgu', 'Pickup', 'KİLİT 2', '10 Skor', '11 Ses & miks', '12 Master', '13 Teslim']);
    const bul = (ad: string) => s.find((x) => x.adimAd === ad);
    expect(bul('5 Storyboard')?.durum).toBe('keyframe var · göz denetimi tamam · niyet onaylı');
    expect(bul('7 Çekim')?.durum).toBe('motor h3 · 3 take');
    expect(bul('8 Dailies')?.durum).toContain('sc01_sh01_t2');
    expect(bul('8 Dailies')?.durum).toContain('1 RED, 1 YEDEK');
    expect(bul('9 Kurgu')?.durum).toBe('kurguda');
    expect(bul('Pickup')?.durum).toBe('1 kayıt (açık)');
    expect(bul('6 Animatik')).toMatchObject({ izlenmiyor: true, durum: 'plan bazında izlenmiyor' });
    expect(bul('10 Skor')?.izlenmiyor).toBe(true);
    expect(bul('7 Çekim')?.izlenmiyor).toBe(false);
    // "Git" hedefleri 13 adım kimliğidir: Animatik ve Skor iki ayrı adım (eskiden ikisi de uretim:besteci).
    expect(s.map((x) => x.adim)).toEqual(['storyboard', 'animatik', 'kilit-1', 'cekim', 'dailies', 'kurgu', 'kurgu', 'kilit-2', 'skor', 'ses', 'master', 'teslim']);
    // Kapılar film bazında: satır yalnız kapıya götürür, plan durumu uydurmaz.
    expect(bul('KİLİT 1')).toMatchObject({ izlenmiyor: true, durum: 'film bazında kilit; kapıya bakın' });
    expect(bul('KİLİT 2')?.adim).toBe('kilit-2');
  });

  it('take ve kayıt yokken sade metinler', () => {
    const s = planSatirlari('sc01_sh02', VERI);
    const bul = (ad: string) => s.find((x) => x.adimAd === ad);
    expect(bul('5 Storyboard')?.durum).toMatch(/^keyframe yok/);
    expect(bul('7 Çekim')?.durum).toBe('motor kod · take yok');
    expect(bul('8 Dailies')?.durum).toBe('seçili take yok');
    expect(bul('9 Kurgu')?.durum).toBe('kurguda değil');
    expect(bul('Pickup')?.durum).toBe('kayıt yok');
  });

  it('plan veri setinde yoksa boş liste', () => {
    expect(planSatirlari('yok_sh99', VERI)).toEqual([]);
    expect(planSatirlari('sc01_sh01', {})).toEqual([]);
  });
});

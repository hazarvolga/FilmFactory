import { describe, expect, it } from 'vitest';
import type { DailiesData, DailiesTake } from '../../../types';
import type { PickupListesi } from '../../../types';
import { bekleyenPickuplar, planTakeSayisi, yenidenCekilecekler } from './planHesaplari';

const take = (shot: string, ad: string, karar: string) => ({ take: ad, shot, karar }) as DailiesTake;
const grup = (shot_id: string, takes: DailiesTake[]) => ({ shot_id, purpose: '', priority: '', selected_take: null, takes });

const DAILIES = {
  slug: 'f', total_takes: 3, dur_active: false,
  groups: [
    grup('A', [take('A', 'A_t1', 'RED'), take('A', 'A_t2', '')]),
    grup('B', [take('B', 'B_t1', 'SECILDI')]),
    grup('C', []),
  ],
} as DailiesData;

const pickup = (pickup_id: string, durum: string) => ({ pickup_id, kaynak_shot: 'A', coverage_turu: 'insert', gerekce: 'g', oncelik: 'onemli', hedef_sure_s: 3, durum });

describe('planHesaplari', () => {
  it('yenidenCekilecekler: take var, SECILDI yok, en az bir RED; plan sırası korunur', () => {
    expect(yenidenCekilecekler(DAILIES)).toEqual(['A']);
    expect(yenidenCekilecekler(undefined)).toEqual([]);
  });

  it('yenidenCekilecekler: bozuk veri (groups yok) boş liste', () => {
    expect(yenidenCekilecekler({} as DailiesData)).toEqual([]);
  });

  it('bekleyenPickuplar: yalnız acik ve planlandi', () => {
    const p = { pickups: [pickup('1', 'acik'), pickup('2', 'kabul'), pickup('3', 'planlandi')], gecerli_durumlar: [], gecerli_coverage_turleri: [], gecerli_oncelikler: [] } as PickupListesi;
    expect(bekleyenPickuplar(p).map((x) => x.pickup_id)).toEqual(['1', '3']);
    expect(bekleyenPickuplar(undefined)).toEqual([]);
  });

  it('planTakeSayisi: plan başına take', () => {
    expect(planTakeSayisi(DAILIES)).toEqual({ A: 2, B: 1, C: 0 });
    expect(planTakeSayisi(undefined)).toEqual({});
  });
});

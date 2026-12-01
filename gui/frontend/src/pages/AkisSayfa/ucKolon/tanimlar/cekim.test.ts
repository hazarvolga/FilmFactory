import { describe, expect, it } from 'vitest';
import type { Approvals, DailiesData, DailiesTake, PickupListesi, StoryboardData } from '../../../../types';
import { cekimKolonlari } from './cekim';

const take = (shot: string, ad: string, karar: string) => ({ take: ad, shot, karar }) as DailiesTake;
const grup = (shot_id: string, takes: DailiesTake[]) => ({ shot_id, purpose: '', priority: '', selected_take: null, takes });
const DAILIES = {
  slug: 'f', total_takes: 3, dur_active: false,
  groups: [grup('A', [take('A', 'A_t1', 'RED'), take('A', 'A_t2', '')]), grup('B', [take('B', 'B_t1', 'SECILDI')]), grup('C', [])],
} as DailiesData;

const shot = (id: string, keyframe: string | null) => ({ id, keyframe, purpose: `${id} amacı` });
const STORYBOARD = { shots: [shot('A', 'a.png'), shot('B', 'b.png'), shot('C', null)] } as unknown as StoryboardData;
const BOS_DAILIES = { slug: 'f', total_takes: 0, dur_active: false, groups: [] } as DailiesData;

describe('cekimKolonlari', () => {
  it('3 plan, 0 take: eylem devre dışı ve neden "Henüz take yok"', () => {
    const t = cekimKolonlari({ storyboard: STORYBOARD, dailies: BOS_DAILIES });
    expect(t.eylem).toEqual({ metin: 'Devam → 8 Dailies', tur: 'devam', hedefId: 'dailies', devreDisi: true, neden: 'Henüz take yok' });
    expect(t.sol.satirlar.filter((s) => s.id.startsWith('plan:'))).toHaveLength(3);
  });

  it('take varken eylem açık', () => {
    const t = cekimKolonlari({ storyboard: STORYBOARD, dailies: DAILIES });
    expect(t.eylem.devreDisi).toBe(false);
    expect(t.eylem.neden).toBeNull();
  });

  it("RED'li plan sol kolonda 'donen:A'; keyframe'siz plan eksik; bayat göz denetimi uyarı", () => {
    const approvals = { keyframe: { A: 'ok', B: 'bayat' } } as unknown as Approvals;
    const t = cekimKolonlari({ storyboard: STORYBOARD, dailies: DAILIES, approvals });
    const satir = (id: string) => t.sol.satirlar.find((s) => s.id === id);
    expect(satir('donen:A')).toMatchObject({ planId: 'A' });
    expect(satir('plan:C')).toMatchObject({ durum: 'eksik', planId: 'C' });
    expect(satir('plan:B')).toMatchObject({ durum: 'uyari' });
    expect(satir('plan:A')).toMatchObject({ durum: 'ok' });
  });

  it('bekleyen pickup satırları ve sunucu bilgi satırı', () => {
    const pickup = {
      pickups: [{ pickup_id: 'p1', kaynak_shot: 'A', coverage_turu: 'insert', gerekce: 'el yakın', oncelik: 'onemli', hedef_sure_s: 3, durum: 'acik' }],
      gecerli_durumlar: [], gecerli_coverage_turleri: [], gecerli_oncelikler: [],
    } as PickupListesi;
    const t = cekimKolonlari({ storyboard: STORYBOARD, pickup });
    expect(t.sol.satirlar.find((s) => s.id === 'pickup:p1')).toMatchObject({ planId: 'A' });
    expect(t.sol.satirlar.some((s) => s.durum === 'bilgi' && s.etiket === "Bekleyen pickup'lar bir sonraki çekim koşusuna sunucu tarafından eklenir.")).toBe(true);
  });

  it('sağ kolon plan başına take sayısı', () => {
    const t = cekimKolonlari({ storyboard: STORYBOARD, dailies: DAILIES });
    expect(t.sag.satirlar.find((s) => s.id === 'take:A')).toMatchObject({ deger: '2 take', durum: 'ok' });
    expect(t.sag.satirlar.find((s) => s.id === 'take:C')).toMatchObject({ deger: 'take yok', durum: 'eksik' });
  });

  it('boş veri: sol satır yok, bos metni dolu', () => {
    const t = cekimKolonlari({});
    expect(t.sol.satirlar).toHaveLength(0);
    expect(t.sol.bos.length).toBeGreaterThan(0);
    expect(t.sag.bos.length).toBeGreaterThan(0);
  });
});

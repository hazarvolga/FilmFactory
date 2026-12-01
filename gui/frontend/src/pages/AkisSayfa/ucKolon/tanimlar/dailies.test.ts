import { describe, expect, it } from 'vitest';
import type { DailiesData, QueueData } from '../../../../types';
import type { KolonBaglami } from '../kolonTipleri';
import { dailiesKolonlari } from './dailies';

const B: KolonBaglami = { ileri: { id: 'uretim:kurgu', ad: 'Kurgu' }, hatalar: {} };
const grup = (shot_id: string, kararlar: string[], selected_take: string | null = null) => ({
  shot_id, selected_take, takes: kararlar.map((karar, i) => ({ take: `${shot_id}_t${i + 1}`, karar })),
});

describe('dailiesKolonlari', () => {
  it('SECILDI yok: eylem devre dışı ve nedeni', () => {
    const t = dailiesKolonlari({ dailies: { groups: [grup('A', ['RED', ''])] } as unknown as DailiesData }, B);
    expect(t.eylem).toMatchObject({ metin: 'Devam → 9 Kurgu', hedefId: 'uretim:kurgu', devreDisi: true, neden: 'Kurgu için seçili take yok' });
  });

  it('seçili take sağda ok, seçimsiz plan uyarı ve çekmeceye açılır', () => {
    const t = dailiesKolonlari({ dailies: { groups: [grup('A', ['SECILDI'], 'A_t1'), grup('B', ['YEDEK'])] } as unknown as DailiesData }, B);
    expect(t.sag.satirlar.find((s) => s.id === 'secili:A')).toMatchObject({ durum: 'ok', deger: 'A_t1' });
    expect(t.sag.satirlar.find((s) => s.id === 'secimsiz:B')).toMatchObject({ durum: 'uyari', planId: 'B' });
    expect(t.eylem.devreDisi).toBe(false);
  });

  it('sol: plan başına take ve kuyrukta bekleyen iş sayısı', () => {
    const queue = { items: [{ id: 1, durum: 'bekliyor' }, { id: 2, durum: 'tamam' }, { id: 3, durum: 'bekliyor' }] } as unknown as QueueData;
    const t = dailiesKolonlari({ dailies: { groups: [grup('A', ['', ''])] } as unknown as DailiesData, queue }, B);
    expect(t.sol.satirlar.find((s) => s.id === 'take:A')).toMatchObject({ deger: '2 take' });
    expect(t.sol.satirlar.find((s) => s.id === 'kuyruk')).toMatchObject({ deger: '2 iş bekliyor' });
  });

  it('dailies yüklenmemiş ya da okunamamışsa eylem kapanmaz', () => {
    expect(dailiesKolonlari({}, B).eylem.devreDisi).toBe(false);
    expect(dailiesKolonlari({}, { ...B, hatalar: { dailies: 'x' } }).eylem).toMatchObject({ devreDisi: false, neden: 'Seçim durumu okunamadı' });
  });
});

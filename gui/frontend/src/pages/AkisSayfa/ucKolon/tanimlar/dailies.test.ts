import { describe, expect, it } from 'vitest';
import type { DailiesData, QueueData } from '../../../../types';
import type { KolonBaglami } from '../kolonTipleri';
import { dailiesKolonlari, filmYolu } from './dailies';

const B: KolonBaglami = { ileri: { id: 'kurgu', ad: '9 Kurgu' }, hatalar: {} };
const grup = (shot_id: string, kararlar: string[], selected_take: string | null = null) => ({
  shot_id, selected_take, takes: kararlar.map((karar, i) => ({ take: `${shot_id}_t${i + 1}`, karar })),
});

describe('dailiesKolonlari', () => {
  it('SECILDI yok: eylem açık kalır, yumuşak uyarı; adım tamamsa uyarı yok; karar küçük harfli olsa da sayılır', () => {
    const v = { dailies: { groups: [grup('A', ['RED', ''])] } as unknown as DailiesData };
    expect(dailiesKolonlari(v, B).eylem).toMatchObject({ metin: 'Devam → 9 Kurgu', hedefId: 'kurgu', devreDisi: false, neden: 'Kurgu için seçili take yok. Yine de geçebilirsiniz.' });
    expect(dailiesKolonlari(v, { ...B, asama: 'tamam' }).eylem.neden).toBeNull();
    expect(dailiesKolonlari({ dailies: { groups: [grup('A', ['secildi'])] } as unknown as DailiesData }, B).eylem.neden).toBeNull();
  });

  it('seçili take sağda ok, seçimsiz plan uyarı ve çekmeceye açılır', () => {
    const t = dailiesKolonlari({ dailies: { groups: [grup('A', ['SECILDI'], 'A_t1'), grup('B', ['YEDEK'])] } as unknown as DailiesData }, B);
    expect(t.sag.satirlar.find((s) => s.id === 'secili:A')).toMatchObject({ durum: 'ok', deger: 'A_t1' });
    expect(t.sag.satirlar.find((s) => s.id === 'secimsiz:B')).toMatchObject({ durum: 'uyari', planId: 'B' });
    expect(t.eylem.devreDisi).toBe(false);
  });

  it('sol: plan başına take ve kuyrukta bekleyen (yalnız bu filmin) iş sayısı', () => {
    const queue = { items: [
      { id: 1, durum: 'bekliyor', komut: ['cekim', 'Filmler/f'] }, { id: 2, durum: 'tamam', komut: ['cekim', 'Filmler/f'] },
      { id: 3, durum: 'bekliyor', komut: ['cekim', 'Filmler/f'] }, { id: 4, durum: 'bekliyor', komut: ['cekim', 'Filmler/baska'] },
    ] } as unknown as QueueData;
    const t = dailiesKolonlari({ dailies: { groups: [grup('A', ['', ''])] } as unknown as DailiesData, queue }, { ...B, slug: 'f' });
    expect(t.sol.satirlar.find((s) => s.id === 'take:A')).toMatchObject({ deger: '2 take' });
    expect(t.sol.satirlar.find((s) => s.id === 'kuyruk')).toMatchObject({ deger: '2 iş bekliyor' });
  });

  it('kuyruk süzgeci mutlak film yollarını da tanır; başka filmi ve önek benzerini saymaz', () => {
    expect(filmYolu('/Users/x/dev/shared/FilmFactory/Filmler/f', 'f')).toBe(true);
    expect(filmYolu('/Users/x/Filmler/f/', 'f')).toBe(true);
    expect(filmYolu('--film=/abs/Filmler/f', 'f')).toBe(true);
    expect(filmYolu('Filmler/f', 'f')).toBe(true);
    expect(filmYolu('/abs/Filmler/af', 'f')).toBe(false);
    expect(filmYolu('/abs/Filmler/f/04_cekim/takes', 'f')).toBe(true);
    expect(filmYolu('/abs/Filmler/f2', 'f')).toBe(false);
    expect(filmYolu(3, 'f')).toBe(false);
    const queue = { items: [
      { id: 1, durum: 'bekliyor', komut: ['python', 'sinema.py', 'cekim', '/Users/x/Filmler/f'] },
      { id: 2, durum: 'bekliyor', komut: ['cekim', '/Users/x/Filmler/baska'] },
    ] } as unknown as QueueData;
    const t = dailiesKolonlari({ queue }, { ...B, slug: 'f' });
    expect(t.sol.satirlar.find((s) => s.id === 'kuyruk')).toMatchObject({ deger: '1 iş bekliyor' });
  });

  it('dailies yüklenmemiş ya da okunamamışsa eylem kapanmaz', () => {
    expect(dailiesKolonlari({}, B).eylem.devreDisi).toBe(false);
    expect(dailiesKolonlari({}, { ...B, hatalar: { dailies: 'x' } }).eylem).toMatchObject({ devreDisi: false, neden: 'Seçim durumu okunamadı' });
  });
});

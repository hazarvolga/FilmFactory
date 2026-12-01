import { beforeEach, describe, expect, it, vi } from 'vitest';

const { apiFetch } = vi.hoisted(() => ({ apiFetch: vi.fn() }));
vi.mock('../../../api', () => ({ apiFetch }));

import type { DailiesData } from '../../../types';
import { ekCekimIste, redYapilacaklar, seedOnerisi, yenidenCekIste } from './eksikIstemcisi';

const DAILIES = {
  groups: [{ shot_id: 'A', selected_take: null, takes: [
    { take: 'A1', karar: 'SECILDI' }, { take: 'A2', karar: 'YEDEK' }, { take: 'A3', karar: 'RED' }, { take: 'A4', karar: '' },
  ] }],
} as unknown as DailiesData;

describe('eksikIstemcisi', () => {
  beforeEach(() => { apiFetch.mockReset(); });

  it('redYapilacaklar: SECILDI ve zaten RED olmayanlar', () => {
    expect(redYapilacaklar(DAILIES, 'A')).toEqual(['A2', 'A4']);
    expect(redYapilacaklar(DAILIES, 'yok')).toEqual([]);
  });

  it('yenidenCekIste: sırayla PATCH vote {karar: RED}; ilerleme bildirir; son yanıtın dailies\'i', async () => {
    apiFetch.mockResolvedValueOnce({ dailies: { groups: [1] } }).mockResolvedValueOnce({ dailies: { groups: [2] } });
    const ilerleme = vi.fn();
    const r = await yenidenCekIste('f', ['A2', 'A4'], ilerleme);
    expect(apiFetch.mock.calls).toEqual([
      ['/api/projects/f/dailies/A2/vote', { method: 'PATCH', body: JSON.stringify({ karar: 'RED' }) }],
      ['/api/projects/f/dailies/A4/vote', { method: 'PATCH', body: JSON.stringify({ karar: 'RED' }) }],
    ]);
    expect(ilerleme.mock.calls).toEqual([[1, 2], [2, 2]]);
    expect(r).toEqual({ yapilan: ['A2', 'A4'], hatalar: [], dailies: { groups: [2] } });
  });

  it('yenidenCekIste: kısmi hata kalanları durdurmaz, hangisinin kaldığını söyler', async () => {
    apiFetch.mockResolvedValueOnce({ dailies: { groups: [1] } }).mockRejectedValueOnce(new Error('kilitli')).mockResolvedValueOnce({ dailies: { groups: [3] } });
    const r = await yenidenCekIste('f', ['A1', 'A2', 'A3']);
    expect(r).toEqual({ yapilan: ['A1', 'A3'], hatalar: [{ take: 'A2', mesaj: 'kilitli' }], dailies: { groups: [3] } });
  });

  it('ekCekimIste: POST pickup gövdesi', async () => {
    apiFetch.mockResolvedValue({ pickup: { pickup_id: 'p1' } });
    const girdi = { kaynak_shot: 'A', coverage_turu: 'insert', gerekce: 'el yakın', oncelik: 'onemli', hedef_sure_s: 3 };
    expect(await ekCekimIste('f', girdi)).toEqual({ pickup_id: 'p1' });
    expect(apiFetch).toHaveBeenCalledWith('/api/projects/f/pickup', { method: 'POST', body: JSON.stringify(girdi) });
  });

  it('seedOnerisi: kurtarma planı deneme 1 (salt okunur), yeni seed', async () => {
    apiFetch.mockResolvedValue({ plan: { degisen_alan: 'seed', yeni: 4242 } });
    expect(await seedOnerisi('f', 'A')).toBe('4242');
    expect(apiFetch).toHaveBeenCalledWith('/api/projects/f/kurtarma/plan', {
      method: 'POST', body: JSON.stringify({ shot_id: 'A', hata_sinifi: 'kalite', deneme_no: 1 }),
    });
    apiFetch.mockResolvedValue({ plan: { degisen_alan: 'action', yeni: 'x' } });
    expect(await seedOnerisi('f', 'A')).toBeNull();
  });
});

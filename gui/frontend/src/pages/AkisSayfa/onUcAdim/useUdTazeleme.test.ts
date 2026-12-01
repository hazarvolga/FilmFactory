import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { apiFetch, yazimDinle } from '../../../api';
import { UD_BEKLEME_MS, useUdTazeleme } from './useUdTazeleme';

function yanit() {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, statusText: '', text: async () => '{}' }) as Response));
}
const yaz = (yol: string, method = 'PATCH') => apiFetch(yol, { method, body: '{}' });

describe('useUdTazeleme (yazım sonrası tek okuma)', () => {
  beforeEach(() => { vi.useFakeTimers(); yanit(); });
  afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

  it('ardışık yazımlar (anlatım otomatik kaydı, "Yeniden çek"in N PATCH\'i) 400 ms sonra tek okuma yapar; başka film yok sayılır', async () => {
    const oku = vi.fn(async () => undefined);
    renderHook(() => useUdTazeleme('f', oku, 'brief'));
    await act(async () => {
      await yaz('/api/projects/f/story/anlatim', 'PUT');
      await yaz('/api/projects/f/dailies/t1/vote');
      await yaz('/api/projects/f/dailies/t2/vote');
      await yaz('/api/projects/g/dailies/t3/vote');
    });
    await act(async () => { vi.advanceTimersByTime(UD_BEKLEME_MS - 1); });
    expect(oku).not.toHaveBeenCalled();
    await act(async () => { vi.advanceTimersByTime(1); });
    expect(oku).toHaveBeenCalledTimes(1);
  });

  it('unmount bekleyen okumayı iptal eder ve dinleyiciyi bırakır', async () => {
    const oku = vi.fn(async () => undefined);
    const { unmount } = renderHook(() => useUdTazeleme('f', oku, 'brief'));
    await act(async () => { await yaz('/api/projects/f/x'); });
    unmount();
    await act(async () => { vi.advanceTimersByTime(UD_BEKLEME_MS * 2); });
    await act(async () => { await yaz('/api/projects/f/x'); });
    await act(async () => { vi.advanceTimersByTime(UD_BEKLEME_MS * 2); });
    expect(oku).not.toHaveBeenCalled();
  });

  it('hemen(): yazımın sahibi sonucu beklerken bekleyen okuma iptal edilir, toplam tek okuma (müzik modu, kilit kapısı)', async () => {
    const oku = vi.fn(async () => undefined);
    const { result } = renderHook(() => useUdTazeleme('f', oku, 'brief'));
    await act(async () => {
      await yaz('/api/projects/f/muzik-modu', 'PUT');
      await result.current();
    });
    await act(async () => { vi.advanceTimersByTime(UD_BEKLEME_MS * 2); });
    expect(oku).toHaveBeenCalledTimes(1);
  });

  it('Dailies\'ten çıkışta yazım elle duyurulur (film dinleyicileri), başka adım geçişlerinde duyurulmaz', async () => {
    const oku = vi.fn(async () => undefined);
    const duyulan = vi.fn();
    const birak = yazimDinle(duyulan);
    const { rerender } = renderHook(({ id }) => useUdTazeleme('f', oku, id), { initialProps: { id: 'cekim' as string | null } });
    rerender({ id: 'kurgu' });
    rerender({ id: 'dailies' });
    expect(duyulan).not.toHaveBeenCalled();
    rerender({ id: 'kurgu' });
    expect(duyulan).toHaveBeenCalledWith('f');
    await act(async () => { vi.advanceTimersByTime(UD_BEKLEME_MS); });
    expect(oku).toHaveBeenCalledTimes(1);
    birak();
  });
});

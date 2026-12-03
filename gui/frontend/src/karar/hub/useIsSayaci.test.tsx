import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, renderHook } from '@testing-library/react';

vi.mock('../api', async (orijinal) => ({
  ...(await orijinal<typeof import('../api')>()),
  kuyrukOku: vi.fn(),
  isleriOku: vi.fn(),
}));
import { isleriOku, kuyrukOku } from '../api';
import { useIsSayaci } from './useIsSayaci';

const kuyrukMock = vi.mocked(kuyrukOku);
const isMock = vi.mocked(isleriOku);

async function tikla(ms: number) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
  });
}

describe('useIsSayaci', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    kuyrukMock.mockReset();
    isMock.mockReset();
  });
  afterEach(() => vi.useRealTimers());

  it('uçlar hata verirse null döner ve atmaz', async () => {
    kuyrukMock.mockRejectedValue(new Error('yok'));
    isMock.mockRejectedValue(new Error('yok'));
    const { result } = renderHook(() => useIsSayaci(1000));
    await tikla(0);
    expect(result.current).toBeNull();
  });

  it('bir uç düşerse sayaç gizlenir (null)', async () => {
    kuyrukMock.mockRejectedValue(new Error('yok'));
    isMock.mockResolvedValue([
      { job_id: 'a', command_label: 'x', status: 'running', started_at: 't' },
    ]);
    const { result } = renderHook(() => useIsSayaci(1000));
    await tikla(0);
    expect(result.current).toBeNull();
  });

  it('aralıkta yeniden okur', async () => {
    kuyrukMock.mockResolvedValue({ items: [], pending_minutes: 0 });
    isMock.mockResolvedValue([]);
    renderHook(() => useIsSayaci(1000));
    await tikla(0);
    const ilk = kuyrukMock.mock.calls.length;
    await tikla(1000);
    expect(kuyrukMock.mock.calls.length).toBeGreaterThan(ilk);
  });

  it('unmount sonrası zamanlayıcıyı temizler', async () => {
    kuyrukMock.mockResolvedValue({ items: [], pending_minutes: 0 });
    isMock.mockResolvedValue([]);
    const { unmount } = renderHook(() => useIsSayaci(1000));
    await tikla(0);
    unmount();
    const sayi = kuyrukMock.mock.calls.length;
    await tikla(5000);
    expect(kuyrukMock.mock.calls.length).toBe(sayi);
    expect(vi.getTimerCount()).toBe(0);
  });
});

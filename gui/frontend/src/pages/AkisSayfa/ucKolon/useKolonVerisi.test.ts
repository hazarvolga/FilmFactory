import { renderHook, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const { apiFetch } = vi.hoisted(() => ({ apiFetch: vi.fn() }));
vi.mock('../../../api', () => ({ apiFetch }));

import { useKolonVerisi, type Kaynak } from './useKolonVerisi';

const KAYNAKLAR: ReadonlyArray<Kaynak> = ['storyboard', 'dailies'];

describe('useKolonVerisi', () => {
  beforeEach(() => { apiFetch.mockReset(); });

  it('bir kaynağın hatası diğerini etkilemez', async () => {
    apiFetch.mockImplementation(async (url: string) => {
      if (url.endsWith('/dailies')) throw new Error('dailies okunamadı');
      return { shots: [{ id: 'sc01_sh01' }] };
    });
    const { result } = renderHook(() => useKolonVerisi('f', KAYNAKLAR, 0));
    await waitFor(() => expect(result.current.yukleniyor).toBe(false));
    expect(result.current.hatalar.dailies).toBe('dailies okunamadı');
    expect(result.current.veri.storyboard).toEqual({ shots: [{ id: 'sc01_sh01' }] });
    expect(apiFetch).toHaveBeenCalledWith('/api/projects/f/storyboard');
    expect(apiFetch).toHaveBeenCalledWith('/api/projects/f/dailies');
    for (const [, init] of apiFetch.mock.calls) expect(init).toBeUndefined();
  });

  it('tick artınca iki uç yeniden çağrılır', async () => {
    apiFetch.mockResolvedValue({});
    const { result, rerender } = renderHook(({ t }) => useKolonVerisi('f', KAYNAKLAR, t), { initialProps: { t: 0 } });
    await waitFor(() => expect(result.current.yukleniyor).toBe(false));
    expect(apiFetch).toHaveBeenCalledTimes(2);
    rerender({ t: 1 });
    await waitFor(() => expect(apiFetch).toHaveBeenCalledTimes(4));
  });

  it('slug değişince eski yanıt uygulanmaz', async () => {
    let coz: (v: unknown) => void = () => undefined;
    apiFetch.mockImplementation((url: string) => (url.includes('/eski/')
      ? new Promise((r) => { coz = r; })
      : Promise.resolve({ shots: [{ id: 'yeni' }] })));
    const { result, rerender } = renderHook(({ s }) => useKolonVerisi(s, ['storyboard'], 0), { initialProps: { s: 'eski' } });
    rerender({ s: 'yeni' });
    await waitFor(() => expect(result.current.veri.storyboard).toEqual({ shots: [{ id: 'yeni' }] }));
    coz({ shots: [{ id: 'eski' }] });
    await new Promise((r) => setTimeout(r, 0));
    expect(result.current.veri.storyboard).toEqual({ shots: [{ id: 'yeni' }] });
  });

  it('kuyruk ucu slug içermez; boş kaynak listesi istek atmaz', async () => {
    apiFetch.mockResolvedValue({ items: [] });
    const { result } = renderHook(() => useKolonVerisi('f', ['queue'], 0));
    await waitFor(() => expect(result.current.veri.queue).toEqual({ items: [] }));
    expect(apiFetch).toHaveBeenCalledWith('/api/queue');
    apiFetch.mockClear();
    renderHook(() => useKolonVerisi('f', [], 0));
    expect(apiFetch).not.toHaveBeenCalled();
  });
});

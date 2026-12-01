import { act, renderHook, waitFor } from '@testing-library/react';
import { createElement, type ReactNode } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const { apiFetch } = vi.hoisted(() => ({ apiFetch: vi.fn() }));
vi.mock('../../../api', () => ({ apiFetch }));

import { useKolonVerisi, type Kaynak } from './useKolonVerisi';
import { KolonOnbellegiBaglami, onbellekOlustur } from './kolonOnbellegi';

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

  it('paylaşılan önbellek: başarısız GET kalıcı değildir, yeni bağlanan okuyucu yeniden çeker; "Yeniden dene" (yenile) diğer okuyucuyla aynı tazelikte buluşur', async () => {
    const o = onbellekOlustur();
    const sarmal = ({ children }: { children: ReactNode }) => createElement(KolonOnbellegiBaglami.Provider, { value: o }, children);
    apiFetch.mockRejectedValueOnce(new Error('500')).mockResolvedValue({ groups: [] });
    const ilk = renderHook(() => useKolonVerisi('f', ['dailies'], 0), { wrapper: sarmal });
    await waitFor(() => expect(ilk.result.current.hatalar.dailies).toBe('500'));
    ilk.unmount();
    const ikinci = renderHook(() => useKolonVerisi('f', ['dailies'], 0), { wrapper: sarmal });
    await waitFor(() => expect(ikinci.result.current.veri.dailies).toEqual({ groups: [] }));
    expect(apiFetch).toHaveBeenCalledTimes(2);
    act(() => ikinci.result.current.yenile());
    await waitFor(() => expect(apiFetch).toHaveBeenCalledTimes(3));
    // Yeniden denemeden sonra açılan okuyucu (çekmece) aynı tazelikte: yeni istek yok.
    const ucuncu = renderHook(() => useKolonVerisi('f', ['dailies'], 0), { wrapper: sarmal });
    await waitFor(() => expect(ucuncu.result.current.veri.dailies).toEqual({ groups: [] }));
    expect(apiFetch).toHaveBeenCalledTimes(3);
  });

  it('tazelenirken önbellekte taze olan kaynak eski değerin üstüne hemen yazılır (eski değer kalmaz)', async () => {
    const o = onbellekOlustur();
    const sarmal = ({ children }: { children: ReactNode }) => createElement(KolonOnbellegiBaglami.Provider, { value: o }, children);
    let n = 0;
    let birak: () => void = () => undefined;
    apiFetch.mockImplementation((url: string) => {
      if (url.endsWith('/storyboard')) { n += 1; return Promise.resolve({ shots: [{ id: `s${n}` }] }); }
      return new Promise((r) => { birak = () => r({ groups: [] }); });
    });
    const { result, rerender } = renderHook(({ t }) => useKolonVerisi('f', ['storyboard', 'dailies'], t), { wrapper: sarmal, initialProps: { t: 0 } });
    await waitFor(() => expect(result.current.veri.storyboard).toEqual({ shots: [{ id: 's1' }] }));
    await act(async () => { birak(); });
    // Başka bir okuyucu storyboard'u yeni tazelikte önceden okur; bu kanca yeni tazeliğe geçince onu hemen gösterir.
    await o.getir('f', 'storyboard', '1:0', () => Promise.resolve({ shots: [{ id: 'taze' }] }));
    await new Promise((r) => setTimeout(r, 0));
    rerender({ t: 1 });
    expect(result.current.veri.storyboard).toEqual({ shots: [{ id: 'taze' }] });
  });

  it('kuyruk yazımı (kaynakBayatla queue) bağlı Dailies kolonunda yalnız kuyruğu yeniden çeker, her film için', async () => {
    const o = onbellekOlustur();
    const sarmal = ({ children }: { children: ReactNode }) => createElement(KolonOnbellegiBaglami.Provider, { value: o }, children);
    apiFetch.mockResolvedValue({ items: [] });
    const a = renderHook(() => useKolonVerisi('f', ['dailies', 'queue'], 0), { wrapper: sarmal });
    const b = renderHook(() => useKolonVerisi('g', ['queue'], 0), { wrapper: sarmal });
    await waitFor(() => expect(a.result.current.yukleniyor).toBe(false));
    await waitFor(() => expect(b.result.current.yukleniyor).toBe(false));
    const kuyrukGet = () => apiFetch.mock.calls.filter(([u]) => u === '/api/queue').length;
    const dailiesGet = () => apiFetch.mock.calls.filter(([u]) => String(u).endsWith('/dailies')).length;
    expect([kuyrukGet(), dailiesGet()]).toEqual([2, 1]);
    act(() => o.kaynakBayatla('queue'));
    a.rerender();
    b.rerender();
    await waitFor(() => expect(kuyrukGet()).toBe(4));
    expect(dailiesGet()).toBe(1);
  });
});

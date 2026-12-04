import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { mediaUrl, type PilotDurum, type PilotYaniti } from './api';
import { usePilot } from './usePilot';

function ornekYanit(durum: PilotDurum, adim: string | null = 'sinopsis'): PilotYaniti {
  return {
    pilot: {
      durum,
      adim,
      karar: durum === 'karar_bekliyor' ? 'sinopsis' : null,
      sor: [],
      gecmis: [],
      uyarilar: [],
      teslim: null,
      son_hata: null,
    },
    omurga: {
      adimlar: [{ id: 'sinopsis', ad: 'Sinopsis', durum: 'bekliyor', ekran: 2 }],
      siradaki: adim,
      kip: 'otomatik',
    },
    ekranlar: { '2': 'Hikâye' },
  };
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('usePilot', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: 'visible',
    });
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it('calisiyor yanıtında 1 sn sonra ikinci istek atılır', async () => {
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValue(jsonResponse(ornekYanit('calisiyor')));
    vi.stubGlobal('fetch', fetchMock);

    const { result } = renderHook(() => usePilot('test-001'));

    await act(async () => {
      await Promise.resolve();
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(result.current.veri?.pilot.durum).toBe('calisiyor');

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000);
    });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it('karar_bekliyor yanıtında 1 sn sonra atılmaz, 5 sn sonra atılır', async () => {
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValue(jsonResponse(ornekYanit('karar_bekliyor')));
    vi.stubGlobal('fetch', fetchMock);

    renderHook(() => usePilot('test-001'));

    await act(async () => {
      await Promise.resolve();
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000);
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(4000);
    });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it('sekme gizliyken yoklama durur', async () => {
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValue(jsonResponse(ornekYanit('calisiyor')));
    vi.stubGlobal('fetch', fetchMock);

    renderHook(() => usePilot('test-001'));

    await act(async () => {
      await Promise.resolve();
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);

    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: 'hidden',
    });
    await act(async () => {
      document.dispatchEvent(new Event('visibilitychange'));
      await vi.advanceTimersByTimeAsync(6000);
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('500 yanıtında hata "Pilot durumu okunamadı" olur ve önceki veri korunur', async () => {
    const ilk = ornekYanit('calisiyor', 'sinopsis');
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse(ilk, 200))
      .mockResolvedValueOnce(new Response('Sunucu hatasi', { status: 500 }));
    vi.stubGlobal('fetch', fetchMock);

    const { result } = renderHook(() => usePilot('test-001'));

    await act(async () => {
      await Promise.resolve();
    });
    expect(result.current.veri).toEqual(ilk);
    expect(result.current.hata).toBeNull();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000);
    });
    expect(result.current.hata).toBe('Pilot durumu okunamadı');
    expect(result.current.veri).toEqual(ilk);
  });

  it('gonder sürerken gonderiliyor true olur ve ikinci çağrı istek atmaz', async () => {
    let cozul!: (r: Response) => void;
    const postPromise = new Promise<Response>((resolve) => {
      cozul = resolve;
    });
    const sonraki = ornekYanit('calisiyor', 'sahneler');
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse(ornekYanit('karar_bekliyor', 'sinopsis')))
      .mockReturnValueOnce(postPromise);
    vi.stubGlobal('fetch', fetchMock);

    const { result } = renderHook(() => usePilot('test-001'));

    await act(async () => {
      await Promise.resolve();
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);

    let ilkGonder!: Promise<boolean>;
    act(() => {
      ilkGonder = result.current.gonder('karar_ver', { karar: 'sinopsis', not: 'Uygun' });
      void result.current.gonder('karar_ver', { karar: 'sinopsis', not: 'Tekrar' });
    });

    expect(result.current.gonderiliyor).toBe(true);
    expect(fetchMock).toHaveBeenCalledTimes(2);

    await act(async () => {
      cozul(jsonResponse(sonraki, 200));
      await ilkGonder;
    });

    expect(result.current.gonderiliyor).toBe(false);
    expect(result.current.veri).toEqual(sonraki);
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock).toHaveBeenLastCalledWith('/api/projects/test-001/pilot/olay', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ad: 'karar_ver',
        veri: { karar: 'sinopsis', not: 'Uygun' },
      }),
    });
  });

  it('ağ hatasında hata gösterir, yenile ile toparlanır ve mediaUrl dışa aktarılır', async () => {
    const ilk = ornekYanit('bosta', null);
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockRejectedValueOnce(new TypeError('Failed to fetch'))
      .mockResolvedValueOnce(jsonResponse(ilk, 200));
    vi.stubGlobal('fetch', fetchMock);

    const { result } = renderHook(() => usePilot('test-001'));

    await act(async () => {
      await Promise.resolve();
    });
    expect(result.current.hata).toBe('Pilot durumu okunamadı');
    expect(result.current.veri).toBeNull();

    await act(async () => {
      result.current.yenile();
      await Promise.resolve();
    });
    expect(result.current.hata).toBeNull();
    expect(result.current.veri).toEqual(ilk);
    expect(mediaUrl('test-001', '09_master/preview.mp4')).toBe(
      '/api/media/test-001/09_master/preview.mp4',
    );
  });
});

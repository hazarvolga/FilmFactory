import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { akisKilitKapat, akisKilitTemizle, akisKilitYaz, sayfaDurumEtiketi, useAkisSayfa, type AkisSayfa } from './akisSayfa';

function sayfa(simdi: string | null = 'brief'): AkisSayfa {
  return { adimlar: [], simdi, toplam: 0, yapilan: 0, kilit: { tumu_acik: false, kayitlar: [] }, sonraki_ekran: { sekme: 'storyboard', ad: 'Niyet ve storyboard' } };
}
const yanit = (govde: unknown, ok = true) =>
  ({ ok, status: ok ? 200 : 500, statusText: 'Hata', text: async () => JSON.stringify(govde) }) as Response;

async function bosalt() { await act(async () => { await Promise.resolve(); await Promise.resolve(); }); }

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

describe('useAkisSayfa', () => {
  it('açılışta uç noktayı bir kez çağırır ve veriyi yükler', async () => {
    const f = vi.fn(async (_url: string) => yanit(sayfa('a')));
    vi.stubGlobal('fetch', f);
    const { result } = renderHook(() => useAkisSayfa('film'));
    expect(result.current.yukleniyor).toBe(true);
    await bosalt();
    expect(f).toHaveBeenCalledTimes(1);
    expect(f.mock.calls[0][0]).toBe('/api/projects/film/akis-sayfa');
    expect(result.current.veri?.simdi).toBe('a');
    expect(result.current.yukleniyor).toBe(false);
    expect(result.current.hata).toBeNull();
  });

  it('sonraki istek hata verirse hata dolar, eski veri korunur', async () => {
    const f = vi.fn()
      .mockResolvedValueOnce(yanit(sayfa('a')))
      .mockResolvedValueOnce(yanit({ detail: 'sunucu düştü' }, false));
    vi.stubGlobal('fetch', f);
    const { result } = renderHook(() => useAkisSayfa('film'));
    await bosalt();
    await act(async () => { vi.advanceTimersByTime(5000); });
    await act(async () => { await result.current.yenile(); });
    expect(result.current.hata).toBe('sunucu düştü');
    expect(result.current.veri?.simdi).toBe('a');
  });

  it('5 sn içindeki yenile çağrıları tek isteğe birleşir ve pencere sonunda çalışır', async () => {
    const f = vi.fn(async () => yanit(sayfa()));
    vi.stubGlobal('fetch', f);
    const { result } = renderHook(() => useAkisSayfa('film'));
    await bosalt();
    act(() => { void result.current.yenile(); void result.current.yenile(); void result.current.yenile(); });
    await act(async () => { vi.advanceTimersByTime(4000); });
    expect(f).toHaveBeenCalledTimes(1);
    await act(async () => { vi.advanceTimersByTime(1100); });
    expect(f).toHaveBeenCalledTimes(2);
    await act(async () => { vi.advanceTimersByTime(10000); });
    expect(f).toHaveBeenCalledTimes(2);
  });

  it('yenile() çekilen veriyle çözülür; hata ve birleşen çağrılarda doğru değer', async () => {
    const f = vi.fn()
      .mockResolvedValueOnce(yanit(sayfa('a')))
      .mockResolvedValueOnce(yanit(sayfa('b')))
      .mockResolvedValueOnce(yanit({ detail: 'düştü' }, false));
    vi.stubGlobal('fetch', f);
    const { result } = renderHook(() => useAkisSayfa('film'));
    await bosalt();
    let birlesen: Array<AkisSayfa | null> = [];
    await act(async () => {
      const p = [result.current.yenile(), result.current.yenile()];
      await vi.advanceTimersByTimeAsync(5100);
      birlesen = await Promise.all(p);
    });
    expect(birlesen.map((v) => v?.simdi)).toEqual(['b', 'b']);
    let hatali: AkisSayfa | null = sayfa('x');
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5100);
      hatali = await result.current.yenile();
    });
    expect(hatali).toBeNull();
  });

  it('eski slug yanıtı yok sayılır', async () => {
    const bekleyenler: Array<(r: Response) => void> = [];
    const f = vi.fn(() => new Promise<Response>((coz) => { bekleyenler.push(coz); }));
    vi.stubGlobal('fetch', f);
    const { result, rerender } = renderHook(({ s }) => useAkisSayfa(s), { initialProps: { s: 'a' } });
    rerender({ s: 'b' });
    expect(f).toHaveBeenCalledTimes(2);
    await act(async () => { bekleyenler[1](yanit(sayfa('yeni'))); });
    await act(async () => { bekleyenler[0](yanit(sayfa('eski'))); });
    expect(result.current.veri?.simdi).toBe('yeni');
  });

  it('pencere odağı yenilemeyi tetikler (aralığa uyarak)', async () => {
    const f = vi.fn(async () => yanit(sayfa()));
    vi.stubGlobal('fetch', f);
    renderHook(() => useAkisSayfa('film'));
    await bosalt();
    act(() => { window.dispatchEvent(new Event('focus')); });
    expect(f).toHaveBeenCalledTimes(1);
    await act(async () => { vi.advanceTimersByTime(5100); });
    expect(f).toHaveBeenCalledTimes(2);
    act(() => { window.dispatchEvent(new Event('focus')); });
    await bosalt();
    expect(f).toHaveBeenCalledTimes(2);
  });

  it('sekme görünür olunca yeniler', async () => {
    const f = vi.fn(async () => yanit(sayfa()));
    vi.stubGlobal('fetch', f);
    renderHook(() => useAkisSayfa('film'));
    await bosalt();
    await act(async () => { vi.advanceTimersByTime(5100); });
    act(() => { document.dispatchEvent(new Event('visibilitychange')); });
    await bosalt();
    expect(f).toHaveBeenCalledTimes(2);
  });
});

describe('sayfaDurumEtiketi', () => {
  it('Türkçe etiketleri verir', () => {
    expect(sayfaDurumEtiketi('yapildi')).toBe('Yapıldı');
    expect(sayfaDurumEtiketi('bekleniyor')).toBe('Sizden bekleniyor');
    expect(sayfaDurumEtiketi('eskimis')).toBe('Eskimiş');
    expect(sayfaDurumEtiketi('sirada')).toBe('Sırada');
  });
});

describe('akisKilitYaz', () => {
  it('PUT ile gövdeyi gönderir ve sayfayı döndürür', async () => {
    const f = vi.fn(async () => yanit(sayfa('x')));
    vi.stubGlobal('fetch', f);
    const s = await akisKilitYaz('film', 'storyboard', true, 'öne almak istiyorum');
    const [url, init] = f.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('/api/projects/film/akis-kilit');
    expect(init.method).toBe('PUT');
    expect(JSON.parse(String(init.body))).toEqual({ adim: 'storyboard', acik: true, neden: 'öne almak istiyorum' });
    expect(s.simdi).toBe('x');
  });
});

describe('akisKilitKapat / akisKilitTemizle', () => {
  it('akisKilitKapat acik=false ve sabit gerekçeyle PUT gönderir', async () => {
    const f = vi.fn(async () => yanit(sayfa('x')));
    vi.stubGlobal('fetch', f);
    await akisKilitKapat('film', 'senaryo');
    const [url, init] = f.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('/api/projects/film/akis-kilit');
    expect(init.method).toBe('PUT');
    expect(JSON.parse(String(init.body))).toEqual({ adim: 'senaryo', acik: false, neden: 'Kilit geri kapatıldı' });
  });

  it('akisKilitTemizle POST ile temizle ucunu çağırır', async () => {
    const f = vi.fn(async () => yanit(sayfa('t')));
    vi.stubGlobal('fetch', f);
    const s = await akisKilitTemizle('film');
    const [url, init] = f.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('/api/projects/film/akis-kilit/temizle');
    expect(init.method).toBe('POST');
    expect(s.simdi).toBe('t');
  });
});

describe('useAkisSayfa canlı yenileme aralığı', () => {
  const gorunurluk = (d: DocumentVisibilityState) =>
    Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => d });
  afterEach(() => { gorunurluk('visible'); });

  it('aralikMs 5000: 4 sn sonra yeni istek yok, 5 sn sonra var', async () => {
    const f = vi.fn(async () => yanit(sayfa()));
    vi.stubGlobal('fetch', f);
    renderHook(() => useAkisSayfa('film', { aralikMs: 5000 }));
    await bosalt();
    expect(f).toHaveBeenCalledTimes(1);
    await act(async () => { vi.advanceTimersByTime(4000); });
    expect(f).toHaveBeenCalledTimes(1);
    await act(async () => { vi.advanceTimersByTime(1100); });
    expect(f).toHaveBeenCalledTimes(2);
  });

  it('5 sn altı aralık 5 sn\'ye yükseltilir', async () => {
    const f = vi.fn(async () => yanit(sayfa()));
    vi.stubGlobal('fetch', f);
    renderHook(() => useAkisSayfa('film', { aralikMs: 1000 }));
    await bosalt();
    await act(async () => { vi.advanceTimersByTime(4000); });
    expect(f).toHaveBeenCalledTimes(1);
    await act(async () => { vi.advanceTimersByTime(1100); });
    expect(f).toHaveBeenCalledTimes(2);
  });

  it('aralikMs null veya yoksa zamanlayıcı yok', async () => {
    const f = vi.fn(async () => yanit(sayfa()));
    vi.stubGlobal('fetch', f);
    renderHook(() => useAkisSayfa('film', { aralikMs: null }));
    renderHook(() => useAkisSayfa('film2'));
    await bosalt();
    await act(async () => { vi.advanceTimersByTime(60000); });
    expect(f).toHaveBeenCalledTimes(2);
  });

  it('unmount sonrası zamanlayıcı kalmaz', async () => {
    const f = vi.fn(async () => yanit(sayfa()));
    vi.stubGlobal('fetch', f);
    const { unmount } = renderHook(() => useAkisSayfa('film', { aralikMs: 5000 }));
    await bosalt();
    unmount();
    await act(async () => { vi.advanceTimersByTime(60000); });
    expect(f).toHaveBeenCalledTimes(1);
    expect(vi.getTimerCount()).toBe(0);
  });

  it('belge gizliyken istek atılmaz', async () => {
    const f = vi.fn(async () => yanit(sayfa()));
    vi.stubGlobal('fetch', f);
    renderHook(() => useAkisSayfa('film', { aralikMs: 5000 }));
    await bosalt();
    gorunurluk('hidden');
    await act(async () => { vi.advanceTimersByTime(30000); });
    expect(f).toHaveBeenCalledTimes(1);
    gorunurluk('visible');
    await act(async () => { vi.advanceTimersByTime(5100); });
    expect(f).toHaveBeenCalledTimes(2);
  });
});

describe('useAkisSayfa sıra ve aralık temizliği', () => {
  it.each([Number.NaN, Number.POSITIVE_INFINITY, -1, 0])('aralikMs %s ise zamanlayıcı yok', async (aralik) => {
    const f = vi.fn(async () => yanit(sayfa()));
    vi.stubGlobal('fetch', f);
    renderHook(() => useAkisSayfa('film', { aralikMs: aralik }));
    await bosalt();
    await act(async () => { vi.advanceTimersByTime(30000); });
    expect(f).toHaveBeenCalledTimes(1);
  });

  it('geç dönen eski istek daha yeni veriyi ezmez ve null ile çözülür', async () => {
    const cozler: Array<(r: Response) => void> = [];
    const f = vi.fn(() => new Promise<Response>((r) => { cozler.push(r); }));
    vi.stubGlobal('fetch', f);
    const { result } = renderHook(() => useAkisSayfa('film'));
    await act(async () => { cozler[0](yanit(sayfa('a'))); });
    await act(async () => { vi.advanceTimersByTime(5000); });
    let eski: Promise<AkisSayfa | null> = Promise.resolve(null);
    act(() => { eski = result.current.yenile(); });
    await act(async () => { vi.advanceTimersByTime(5000); });
    let yeni: Promise<AkisSayfa | null> = Promise.resolve(null);
    act(() => { yeni = result.current.yenile(); });
    expect(f).toHaveBeenCalledTimes(3);
    await act(async () => { cozler[2](yanit(sayfa('c'))); });
    expect(result.current.veri?.simdi).toBe('c');
    await act(async () => { cozler[1](yanit(sayfa('b'))); });
    expect(result.current.veri?.simdi).toBe('c');
    expect((await yeni)?.simdi).toBe('c');
    expect(await eski).toBeNull();
  });

  it('uygula() ile verilen eylem sonucu, ondan önce başlamış isteğin geç yanıtıyla ezilmez', async () => {
    const cozler: Array<(r: Response) => void> = [];
    const f = vi.fn(() => new Promise<Response>((r) => { cozler.push(r); }));
    vi.stubGlobal('fetch', f);
    const { result } = renderHook(() => useAkisSayfa('film'));
    await act(async () => { cozler[0](yanit(sayfa('a'))); });
    await act(async () => { vi.advanceTimersByTime(5000); });
    act(() => { void result.current.yenile(); });
    act(() => { result.current.uygula(sayfa('eylem')); });
    expect(result.current.veri?.simdi).toBe('eylem');
    await act(async () => { cozler[1](yanit(sayfa('eski'))); });
    expect(result.current.veri?.simdi).toBe('eylem');
  });
});

describe('useAkisSayfa uygula() koruması', () => {
  it('eski filme ait uygula() yeni filmde yok sayılır; yeni filmin ilk okuması uygulanır', async () => {
    const f = vi.fn(async (url: string) => yanit(sayfa(url.includes('/b/') ? 'b' : 'a')));
    vi.stubGlobal('fetch', f);
    const { result, rerender } = renderHook(({ s }) => useAkisSayfa(s), { initialProps: { s: 'a' } });
    await bosalt();
    const eskiUygula = result.current.uygula;
    rerender({ s: 'b' });
    act(() => { eskiUygula(sayfa('a-eylem')); });
    await bosalt();
    expect(result.current.veri?.simdi).toBe('b');
    act(() => { eskiUygula(sayfa('a-eylem')); });
    expect(result.current.veri?.simdi).toBe('b');
  });

  it('uygula() eski hata iletisini temizler', async () => {
    const f = vi.fn()
      .mockResolvedValueOnce(yanit(sayfa('a')))
      .mockResolvedValueOnce(yanit({ detail: 'düştü' }, false));
    vi.stubGlobal('fetch', f);
    const { result } = renderHook(() => useAkisSayfa('film'));
    await bosalt();
    await act(async () => { vi.advanceTimersByTime(5000); });
    await act(async () => { await result.current.yenile(); });
    expect(result.current.hata).toBe('düştü');
    act(() => { result.current.uygula(sayfa('x')); });
    expect(result.current.hata).toBeNull();
  });
});

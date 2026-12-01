import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const apiFetch = vi.fn();
vi.mock('../api', () => ({ apiFetch: (...a: unknown[]) => apiFetch(...a) }));

import {
  muzikModuYaz,
  pictureLockKaldir,
  pictureLockVer,
  storyboardOnayiKaldir,
  storyboardOnayiVer,
  uretimDurumGetir,
  useUretimDurum,
  type UretimDurum,
} from './uretimDurum';

function durum(over: Partial<UretimDurum> = {}): UretimDurum {
  return {
    muzik_modu: 'music_first', muzik_modu_kayitli: false,
    kilit_1: { durum: 'yok', zaman: null, not: null, kaynak: null }, kilit_2: { durum: 'yok', zaman: null, not: null, kaynak: null },
    look_dna: { var: false, kilitli: false, uyari_sayisi: 0 }, niyet_bayat: [], tahta_sayisi: 0, animatik_sayisi: 0,
    maketli_cue_sayisi: 0, take_sayisi: 0, klip_sayisi: 0, tema_bayat: [], miks: 'yok', lisans: 'yok', hatalar: [],
    ...over,
  };
}

beforeEach(() => { apiFetch.mockReset(); apiFetch.mockResolvedValue(durum()); });
afterEach(() => { vi.clearAllMocks(); });

describe('uretimDurum istemcisi', () => {
  it('uretimDurumGetir GET ile slug kodlanmış yolu çağırır', async () => {
    await uretimDurumGetir('a b');
    expect(apiFetch).toHaveBeenCalledWith('/api/projects/a%20b/uretim-durum');
  });

  it('muzikModuYaz PUT ve mod gövdesi gönderir', async () => {
    await muzikModuYaz('film', 'picture_first');
    expect(apiFetch).toHaveBeenCalledWith('/api/projects/film/muzik-modu', { method: 'PUT', body: JSON.stringify({ mod: 'picture_first' }) });
  });

  it('pictureLockVer POST ve not gövdesi gönderir', async () => {
    await pictureLockVer('film', 'kurgu kilitli');
    expect(apiFetch).toHaveBeenCalledWith('/api/projects/film/approvals/picture-lock', { method: 'POST', body: JSON.stringify({ note: 'kurgu kilitli' }) });
  });

  it('pictureLockKaldir DELETE çağırır', async () => {
    await pictureLockKaldir('film');
    expect(apiFetch).toHaveBeenCalledWith('/api/projects/film/approvals/picture-lock', { method: 'DELETE' });
  });

  it('storyboardOnayiKaldir DELETE çağırır', async () => {
    await storyboardOnayiKaldir('film');
    expect(apiFetch).toHaveBeenCalledWith('/api/projects/film/approvals/storyboard', { method: 'DELETE' });
  });

  it('storyboardOnayiVer mevcut POST ucunu not ile çağırır', async () => {
    await storyboardOnayiVer('film', 'tahta doğru');
    expect(apiFetch).toHaveBeenCalledWith('/api/projects/film/approvals/storyboard', { method: 'POST', body: JSON.stringify({ note: 'tahta doğru' }) });
  });

  it('kilit uyarısını döndürür, yoksa null', async () => {
    apiFetch.mockResolvedValueOnce({ kilit_uyarisi: 'geçmiş yazılamadı' });
    expect(await storyboardOnayiVer('film', 'n')).toEqual({ kilitUyarisi: 'geçmiş yazılamadı' });
    apiFetch.mockResolvedValueOnce({});
    expect(await pictureLockVer('film', 'n')).toEqual({ kilitUyarisi: null });
    apiFetch.mockResolvedValueOnce({ kilit_uyarisi: 'x' });
    expect(await pictureLockKaldir('film')).toEqual({ kilitUyarisi: 'x' });
  });
});

describe('useUretimDurum', () => {
  it('açılışta ve tick değişince yükler', async () => {
    const { result, rerender } = renderHook(({ t }) => useUretimDurum('film', t), { initialProps: { t: 0 } });
    await act(async () => { await Promise.resolve(); });
    expect(result.current.veri?.muzik_modu).toBe('music_first');
    expect(apiFetch).toHaveBeenCalledTimes(1);
    apiFetch.mockResolvedValueOnce(durum({ muzik_modu: 'picture_first' }));
    rerender({ t: 1 });
    await act(async () => { await Promise.resolve(); });
    expect(apiFetch).toHaveBeenCalledTimes(2);
    expect(result.current.veri?.muzik_modu).toBe('picture_first');
  });

  it('hata olursa önceki veri korunur ve hata dolar', async () => {
    const { result } = renderHook(() => useUretimDurum('film', 0));
    await act(async () => { await Promise.resolve(); });
    apiFetch.mockRejectedValueOnce(new Error('sunucu düştü'));
    await act(async () => { await result.current.yenile(); });
    expect(result.current.hata).toBe('sunucu düştü');
    expect(result.current.veri).not.toBeNull();
  });
});

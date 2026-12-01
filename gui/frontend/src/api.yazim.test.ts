import { afterEach, describe, expect, it, vi } from 'vitest';
import { apiFetch, kuyrukYazimiDinle, yazimDinle } from './api';

function yanit(ok = true) {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok, status: ok ? 200 : 409, statusText: '', text: async () => '{}' }) as Response));
}

describe('yazimDinle (apiFetch yazım olayı)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('başarılı GET dışı yazım film kimliğini (çözülmüş) bildirir; GET, hata ve film dışı yol bildirmez', async () => {
    const dinle = vi.fn();
    const birak = yazimDinle(dinle);
    yanit();
    await apiFetch('/api/projects/f/dailies/t1/vote', { method: 'PATCH', body: '{}' });
    await apiFetch('/api/projects/film%20a/pickup', { method: 'POST', body: '{}' });
    await apiFetch('/api/projects/f/dailies');
    await apiFetch('/api/system/reveal', { method: 'POST', body: '{}' });
    yanit(false);
    await expect(apiFetch('/api/projects/f/approvals/storyboard', { method: 'POST', body: '{}' })).rejects.toThrow();
    expect(dinle.mock.calls).toEqual([['f'], ['film a']]);
    birak();
    yanit();
    await apiFetch('/api/projects/f/x', { method: 'DELETE' });
    expect(dinle).toHaveBeenCalledTimes(2);
  });

  it('bir dinleyicinin hatası yanıtı ve diğer dinleyicileri etkilemez', async () => {
    const ikinci = vi.fn();
    const b1 = yazimDinle(() => { throw new Error('x'); });
    const b2 = yazimDinle(ikinci);
    yanit();
    await expect(apiFetch('/api/projects/f/edit', { method: 'PUT', body: '{}' })).resolves.toEqual({});
    expect(ikinci).toHaveBeenCalledWith('f');
    b1(); b2();
  });

  it('kuyruk yazımı (öğe ekle/sil, temizle) kuyruk dinleyicisine gider, film dinleyicisine gitmez; GET ve hata bildirmez', async () => {
    const kuyruk = vi.fn();
    const film = vi.fn();
    const b1 = kuyrukYazimiDinle(kuyruk);
    const b2 = yazimDinle(film);
    yanit();
    await apiFetch('/api/queue/items', { method: 'POST', body: '{}' });
    await apiFetch('/api/queue/items/q1', { method: 'DELETE' });
    await apiFetch('/api/queue/clean', { method: 'POST', body: '{}' });
    await apiFetch('/api/queue');
    await apiFetch('/api/queueler/x', { method: 'POST', body: '{}' });
    yanit(false);
    await expect(apiFetch('/api/queue/items', { method: 'POST', body: '{}' })).rejects.toThrow();
    expect(kuyruk).toHaveBeenCalledTimes(3);
    expect(film).not.toHaveBeenCalled();
    b1(); b2();
  });
});

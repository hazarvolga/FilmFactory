import { afterEach, describe, expect, it, vi } from 'vitest';
import { fetchHealth } from './health';

const stub = (status: number, body: unknown) =>
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: status < 400, status, text: async () => JSON.stringify(body) }) as Response));

afterEach(() => vi.unstubAllGlobals());

describe('fetchHealth', () => {
  it('503 yanıtının gövdesini okur (status error ve issues korunur)', async () => {
    stub(503, { status: 'error', issues: ['sinema.py not found'], sinema_version: '2.0.0' });
    const h = await fetchHealth();
    expect(h.status).toBe('error');
    expect(h.issues).toEqual(['sinema.py not found']);
    expect(h.sinema_version).toBe('2.0.0');
  });

  it('degraded 200 yanıtını olduğu gibi döndürür', async () => {
    stub(200, { status: 'degraded', issues: ['ffmpeg unavailable'], sinema_version: '2.0.0' });
    expect((await fetchHealth()).status).toBe('degraded');
  });

  it('ağ hatasında error durumu döndürür, fırlatmaz', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('network'); }));
    const h = await fetchHealth();
    expect(h.status).toBe('error');
    expect(h.issues.length).toBe(1);
  });
});

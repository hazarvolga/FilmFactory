import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Blender3DPanel } from './Blender3DPanel';
import { BlenderSceneButton } from './BlenderSceneButton';

function stubFetch(handler: (url: string, init?: RequestInit) => { status: number; body: unknown } | Promise<{ status: number; body: unknown }>) {
  const calls: { url: string; method: string }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, method: init?.method || 'GET' });
    const r = await handler(url, init);
    return { ok: r.status < 400, status: r.status, statusText: 'x', text: async () => JSON.stringify(r.body) } as Response;
  }));
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

describe('Blender çağrıları', () => {
  it('sahne kurma 409 alırsa "GPU meşgul" uyarısı gösterir', async () => {
    stubFetch(() => ({ status: 409, body: { detail: 'Blender Master Set sürüyor' } }));
    render(<BlenderSceneButton slug="f" shotId="s01_p01" notify={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: 'Plan 3B Sahnesini Kur' }));
    const alert = await screen.findByRole('status');
    expect(alert).toHaveTextContent('GPU meşgul');
    expect(alert).toHaveTextContent('Blender Master Set sürüyor');
  });

  it('istek sürerken uzun bekleme göstergesi çıkar, bitince sonuç yazılır', async () => {
    let release: (v: { status: number; body: unknown }) => void = () => {};
    const gate = new Promise<{ status: number; body: unknown }>((r) => { release = r; });
    const calls = stubFetch(() => gate);
    const notify = vi.fn();
    render(<BlenderSceneButton slug="f" shotId="s01_p01" notify={notify} />);
    await userEvent.click(screen.getByRole('button', { name: 'Plan 3B Sahnesini Kur' }));
    expect(await screen.findByText(/3 dakikaya kadar sürebilir/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '3B sahne kuruluyor...' })).toBeDisabled();
    release({ status: 200, body: { ok: true, blend: '04_cekim/blender/s01.blend' } });
    await waitFor(() => expect(notify).toHaveBeenCalledWith('s01_p01: 3B sahne kuruldu.'));
    expect(calls[0]).toEqual({ url: '/api/projects/f/shots/s01_p01/blender-scene', method: 'POST' });
  });

  it('Master Set kurma doğru uca POST eder ve 409 için GPU meşgul der', async () => {
    const calls = stubFetch((url) => (url.endsWith('/story') ? { status: 200, body: { sahneler: [] } } : { status: 409, body: { detail: 'GPU dolu' } }));
    render(<Blender3DPanel slug="f" locations={['galata_gece']} notify={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: 'Master Seti Kur' }));
    expect(await screen.findByText(/GPU meşgul: GPU dolu/)).toBeInTheDocument();
    expect(calls.some((c) => c.url === '/api/projects/f/locations/galata_gece/blender-set' && c.method === 'POST')).toBe(true);
  });

  it('Tüm mekânları kur düğmesi tüm kayıtlı mekânları sırayla kurar', async () => {
    const calls = stubFetch((url) => (url.endsWith('/story') ? { status: 200, body: { sahneler: [] } } : { status: 200, body: { ok: true } }));
    const notify = vi.fn();
    render(<Blender3DPanel slug="f" locations={['galata_gece', 'kamara']} notify={notify} />);
    await userEvent.click(screen.getByRole('button', { name: 'Tüm mekânları kur (2)' }));
    await waitFor(() => expect(notify).toHaveBeenCalledWith('2/2 mekân için Master 3B set kuruldu.'));
    expect(calls.filter((c) => c.url.endsWith('/blender-set')).map((c) => c.url)).toEqual([
      '/api/projects/f/locations/galata_gece/blender-set',
      '/api/projects/f/locations/kamara/blender-set',
    ]);
  });
});

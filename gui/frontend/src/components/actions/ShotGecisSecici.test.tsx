import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ShotGecisSecici } from './ShotGecisSecici';

function kur(gecis: string, props: Partial<Parameters<typeof ShotGecisSecici>[0]> = {}) {
  const f = vi.fn(async (_u: string | URL, _i?: RequestInit) => ({ ok: true, status: 200, statusText: 'OK', text: async () => JSON.stringify({ storyboard: { shots: [] } }) }) as Response);
  vi.stubGlobal('fetch', f);
  const notify = vi.fn();
  const onUpdated = vi.fn();
  render(<ShotGecisSecici slug="demo" shotId="sc01_sh02" gecis={gecis} notify={notify} onUpdated={onUpdated} {...props} />);
  return { f, notify, onUpdated };
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('ShotGecisSecici (önceki plana geçiş)', () => {
  it('üç seçenek: Otomatik, Kesme, Yumuşak geçiş; seçili olan aria-pressed', () => {
    kur('kesme');
    expect(screen.getByRole('group', { name: 'sc01_sh02 önceki plana geçiş' })).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Kesme' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: 'Otomatik' })).toHaveAttribute('aria-pressed', 'false');
    expect(screen.getByRole('button', { name: 'Yumuşak geçiş' })).toHaveAttribute('aria-pressed', 'false');
  });

  it('boş değer Otomatik sayılır', () => {
    kur('');
    expect(screen.getByRole('button', { name: 'Otomatik' })).toHaveAttribute('aria-pressed', 'true');
  });

  it('seçim PATCH meta ile gecis gönderir ve storyboardu günceller', async () => {
    const { f, onUpdated, notify } = kur('');
    await userEvent.click(screen.getByRole('button', { name: 'Kesme' }));
    const patch = f.mock.calls.find(([, i]) => i?.method === 'PATCH');
    expect(patch?.[0]).toBe('/api/projects/demo/shots/sc01_sh02/meta');
    expect(JSON.parse(String(patch?.[1]?.body))).toEqual({ gecis: 'kesme' });
    expect(onUpdated).toHaveBeenCalled();
    expect(notify).toHaveBeenCalledWith(expect.stringMatching(/kesme/i));
  });

  it('Yumuşak geçiş dissolve, Otomatik otomatik gönderir; zaten seçili olana istek atmaz', async () => {
    const { f } = kur('kesme');
    await userEvent.click(screen.getByRole('button', { name: 'Kesme' }));      // seçili: istek yok
    await userEvent.click(screen.getByRole('button', { name: 'Yumuşak geçiş' }));
    const govdeler = f.mock.calls.filter(([, i]) => i?.method === 'PATCH').map(([, i]) => JSON.parse(String(i?.body)));
    expect(govdeler).toEqual([{ gecis: 'dissolve' }]);
  });

  it('hata durumunda notify ile açık mesaj verir ve çökmez', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 422, statusText: 'x', text: async () => JSON.stringify({ detail: 'Gecersiz gecis' }) }) as Response));
    const notify = vi.fn();
    render(<ShotGecisSecici slug="demo" shotId="sc01_sh02" gecis="" notify={notify} onUpdated={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: 'Kesme' }));
    expect(notify).toHaveBeenCalledWith('Gecersiz gecis');
  });
});

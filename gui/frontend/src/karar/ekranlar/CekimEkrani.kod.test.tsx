import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { CekimEkrani } from './CekimEkrani';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

afterEach(() => { vi.restoreAllMocks(); });

const SB = {
  slug: 'gece-treni', aspect: '16:9', fps: 24,
  shots: [{ id: 'sc01_sh03', priority: 'ESSENTIAL', engine: 'kod', duration_s: 3, purpose: 'Pafta', keyframe: null }],
};

/** Paket1 G1: kod render önce denetlenir; iş yalnız "Render'ı başlat" ikinci tıklamasıyla ve belirteçle başlar. */
describe('CekimEkrani kod render onayı', () => {
  it('Kod Üret yalnız dry-run ister, Render’ı başlat belirteçle gerçek isteği gönderir', async () => {
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      const method = init?.method ?? 'GET';
      if (url.endsWith('/storyboard') && method === 'GET') return Promise.resolve(jsonResponse(SB));
      if (url === '/api/queue') return Promise.resolve(jsonResponse({ items: [], pending_minutes: 0 }));
      if (url.endsWith('/kod/render')) {
        const body = JSON.parse(String(init?.body ?? '{}'));
        return Promise.resolve(jsonResponse(body.dry_run
          ? { dry_run: true, ok: true, confirm_token: 'tok-kod', estimate: 'CPU / HTML Canvas · GPU kullanmaz · 1080p' }
          : { ok: true, job_id: 'job-kod' }));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<CekimEkrani slug="gece-treni" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Kod Üret' }));

    const baslat = await screen.findByRole('button', { name: 'Render’ı başlat' });
    expect(screen.getByText(/GPU kullanmaz/)).toBeInTheDocument();
    const govdeler = () => fetchMock.mock.calls
      .filter(([u]) => String(u).endsWith('/kod/render'))
      .map(([, i]) => JSON.parse(String(i?.body ?? '{}')));
    expect(govdeler()).toEqual([{ plan: 'sc01_sh03', dry_run: true }]);

    fireEvent.click(baslat);
    await waitFor(() => expect(govdeler()).toHaveLength(2));
    expect(govdeler()[1]).toEqual({ plan: 'sc01_sh03', dry_run: false, confirm_token: 'tok-kod' });
  });
});

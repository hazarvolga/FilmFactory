import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ShotEngineControls } from './ShotEngineControls';

/** Paket1 G1: kod/render önce denetlenir (dry-run belirteci), iş yalnız onay penceresindeki "Başlat" ile başlar. */
describe('ShotEngineControls kod render onayı', () => {
  afterEach(() => { vi.restoreAllMocks(); });

  it('Kodla üret yalnız dry-run ister; Başlat belirteçle gerçek isteği gönderir', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (_u, init) => {
      const body = JSON.parse(String(init?.body ?? '{}'));
      const yanit = body.dry_run
        ? { dry_run: true, ok: true, confirm_token: 'tok-1', estimate: 'CPU / HTML Canvas · GPU kullanmaz · 1080p' }
        : { ok: true, job_id: 'j1', stream_url: '/api/jobs/j1/stream' };
      return new Response(JSON.stringify(yanit), { status: 200, headers: { 'Content-Type': 'application/json' } });
    });

    render(
      <ShotEngineControls slug="demo" shotId="sh01" engine="kod" kodSablon="veri" showTemplateSelect
        notify={vi.fn()} onUpdated={vi.fn()} />,
    );

    const btns = screen.getAllByRole('button', { name: 'Kodla üret' });
    fireEvent.click(btns[btns.length - 1]);

    const pencere = await screen.findByRole('dialog', { name: /onayi/ });
    expect(pencere.textContent).toContain('GPU kullanmaz');
    const govdeler = () => fetchMock.mock.calls
      .filter(([u]) => String(u).includes('/kod/render'))
      .map(([, i]) => JSON.parse(String(i?.body ?? '{}')));
    expect(govdeler()).toHaveLength(1);
    expect(govdeler()[0]).toMatchObject({ plan: 'sh01', sablon: 'veri', dry_run: true });

    fireEvent.click(screen.getByRole('button', { name: 'Başlat' }));
    await waitFor(() => expect(govdeler()).toHaveLength(2));
    expect(govdeler()[1]).toMatchObject({ plan: 'sh01', sablon: 'veri', dry_run: false, confirm_token: 'tok-1' });
  });

  it('Vazgeç gerçek isteği göndermez', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ dry_run: true, ok: true, confirm_token: 'tok-2' }), {
        status: 200, headers: { 'Content-Type': 'application/json' },
      }),
    );
    render(
      <ShotEngineControls slug="demo" shotId="sh01" engine="kod" kodSablon="veri" showTemplateSelect
        notify={vi.fn()} onUpdated={vi.fn()} />,
    );
    const btns = screen.getAllByRole('button', { name: 'Kodla üret' });
    fireEvent.click(btns[btns.length - 1]);
    await screen.findByRole('dialog', { name: /onayi/ });
    fireEvent.click(screen.getByRole('button', { name: 'Vazgeç' }));
    expect(screen.queryByRole('dialog', { name: /onayi/ })).toBeNull();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});

import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ShotEngineControls } from './ShotEngineControls';

describe('ShotEngineControls 2D şablon kalite ve FPS seçicisi', () => {
  afterEach(() => { vi.restoreAllMocks(); });

  it('2D şablonda (veri) 4K ve 60fps seçilince POST /kod/render gövdesine seviye ve fps iletir', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ ok: true, job_id: 'j1', stream_url: '/api/jobs/j1/stream' }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );

    render(
      <ShotEngineControls
        slug="demo"
        shotId="sh01"
        engine="kod"
        kodSablon="veri"
        showTemplateSelect
        notify={vi.fn()}
        onUpdated={vi.fn()}
      />,
    );

    fireEvent.click(screen.getByLabelText('sh01 render kalitesi'));
    fireEvent.click(screen.getByRole('option', { name: '4K' }));
    fireEvent.click(screen.getByLabelText('sh01 kare hızı'));
    fireEvent.click(screen.getByRole('option', { name: '60 fps' }));

    const btns = screen.getAllByRole('button', { name: 'Kodla üret' });
    fireEvent.click(btns[btns.length - 1]);

    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    const call = fetchMock.mock.calls.find(([u]) => String(u).includes('/kod/render'));
    expect(call).toBeTruthy();
    const body = JSON.parse(String(call?.[1]?.body ?? '{}'));
    expect(body).toMatchObject({ plan: 'sh01', sablon: 'veri', seviye: '4k', fps: 60 });
  });
});

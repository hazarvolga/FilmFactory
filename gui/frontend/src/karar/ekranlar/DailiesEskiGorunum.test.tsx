import { fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { DailiesEskiGorunum } from './DailiesEskiGorunum';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

afterEach(() => vi.restoreAllMocks());

describe('DailiesEskiGorunum · eski Dailies kartları (K8.1)', () => {
  it('harici take yükle, klibi böl ve kurtarma planı kartlarını aynen gösterir', async () => {
    const fetchMock = vi.fn<typeof fetch>((input) => {
      const url = String(input);
      if (url === '/api/projects/f/dailies') {
        return Promise.resolve(jsonResponse({ slug: 'f', total_takes: 0, dur_active: false, groups: [{ shot_id: 'sc01_sh01', purpose: 'Açılış', priority: 'HERO', selected_take: null, takes: [] }] }));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<DailiesEskiGorunum slug="f" />);
    expect(await screen.findByText('Uzun klibi sahnelere böl')).toBeInTheDocument();
    expect(screen.getByText('Başarısız Plan İçin Kurtarma')).toBeInTheDocument();
    expect(screen.getByText('Klip seç ve böl (.mp4)')).toBeInTheDocument();
  });

  it('harici take planı ve kaynağı açılır liste değil çiptir', async () => {
    vi.stubGlobal('fetch', vi.fn<typeof fetch>((input) => {
      if (String(input) === '/api/projects/f/dailies') {
        return Promise.resolve(jsonResponse({ slug: 'f', total_takes: 0, dur_active: false, groups: [
          { shot_id: 'sc01_sh01', purpose: 'A', priority: 'HERO', selected_take: null, takes: [] },
          { shot_id: 'sc01_sh02', purpose: 'B', priority: 'HERO', selected_take: null, takes: [] },
        ] }));
      }
      return Promise.resolve(jsonResponse({}));
    }));
    render(<DailiesEskiGorunum slug="f" />);
    await screen.findByText('Uzun klibi sahnelere böl');
    expect(screen.queryByRole('combobox', { name: 'Harici take planı' })).toBeNull();
    expect(screen.queryByRole('combobox', { name: 'Harici kaynak' })).toBeNull();
    const kaynak = screen.getByRole('radiogroup', { name: 'Harici kaynak' });
    const kling = within(kaynak).getByRole('radio', { name: /Kling/ });
    fireEvent.click(kling);
    expect(kling).toBeChecked();
    const plan = screen.getByRole('radiogroup', { name: 'Harici take planı' });
    const sh2 = within(plan).getByRole('radio', { name: 'sc01_sh02' });
    fireEvent.click(sh2);
    expect(sh2).toBeChecked();
  });
});

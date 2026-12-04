import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { DailiesEkrani } from './DailiesEkrani';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

const ORNEK_DAILIES = {
  slug: 'gece-treni',
  total_takes: 1,
  dur_active: false,
  groups: [
    {
      shot_id: 'sc01_sh01',
      purpose: 'Peron açılışı',
      priority: 'HERO',
      selected_take: null as string | null,
      takes: [
        {
          take: 'sc01_sh01__taslak__s101',
          shot: 'sc01_sh01',
          katman: 'taslak',
          genislik: '640',
          yukseklik: '384',
          seed: '101',
          sure_sn: '3.5',
          kapi: 'GECTI',
          gurultu: '0.1',
          orta_akis: '1.2',
          karar: '',
          not: '',
          izlendi: '',
          mp4_rel: '04_cekim/takes/sc01_sh01__taslak__s101.mp4',
          sheet_rel: '04_cekim/sheets/sc01_sh01__taslak__s101.jpg',
        },
      ],
    },
  ],
};

const alan = () => within(screen.getByRole('region', { name: 'Dailies çalışma alanı' }));

describe('DailiesEkrani', () => {
  it('pafta ve video önizlemesini mediaUrl ile gösterir; İzledim, SECILDI ve gerekçeli RED uçlarını çağırır', async () => {
    const onDegisti = vi.fn();
    let guncel = ORNEK_DAILIES;

    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      const method = init?.method ?? 'GET';

      if (url === '/api/projects/gece-treni/dailies' && method === 'GET') {
        return Promise.resolve(jsonResponse(guncel));
      }
      if (
        url === '/api/projects/gece-treni/takes/sc01_sh01__taslak__s101/watched' &&
        method === 'POST'
      ) {
        guncel = {
          ...guncel,
          groups: [
            {
              ...guncel.groups[0],
              takes: [{ ...guncel.groups[0].takes[0], izlendi: 'evet' }],
            },
          ],
        };
        return Promise.resolve(jsonResponse({ ok: true, dailies: guncel }));
      }
      if (
        url === '/api/projects/gece-treni/dailies/sc01_sh01__taslak__s101/vote' &&
        method === 'PATCH'
      ) {
        const body = JSON.parse(String(init?.body ?? '{}')) as { karar: string; not_?: string };
        guncel = {
          ...guncel,
          groups: [
            {
              ...guncel.groups[0],
              selected_take: body.karar === 'SECILDI' ? 'sc01_sh01__taslak__s101' : null,
              takes: [
                {
                  ...guncel.groups[0].takes[0],
                  karar: body.karar,
                  not: body.not_ ?? guncel.groups[0].takes[0].not,
                },
              ],
            },
          ],
        };
        return Promise.resolve(jsonResponse({ ok: true, dailies: guncel }));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<DailiesEkrani slug="gece-treni" onDegisti={onDegisti} />);

    // Önce pafta resmi görünür (eski görünüm de aynı take'leri gösterir: SPA bölümüne bakılır)
    await screen.findByRole('region', { name: 'Dailies çalışma alanı' });
    const pafta = await alan().findByAltText('Take paftası: sc01_sh01__taslak__s101');
    expect(pafta).toHaveAttribute(
      'src',
      '/api/media/gece-treni/04_cekim/sheets/sc01_sh01__taslak__s101.jpg',
    );

    // Videoyu oynat tıklandığında <video> mediaUrl ile gelir
    fireEvent.click(alan().getByRole('button', { name: 'Videoyu oynat' }));
    const video = alan().getByLabelText('Take video: sc01_sh01__taslak__s101');
    expect(video.tagName).toBe('VIDEO');
    expect(video).toHaveAttribute(
      'src',
      '/api/media/gece-treni/04_cekim/takes/sc01_sh01__taslak__s101.mp4',
    );

    // İzledim
    fireEvent.click(alan().getByRole('button', { name: 'İzledim' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/takes/sc01_sh01__taslak__s101/watched',
        expect.objectContaining({ method: 'POST' }),
      );
    });

    // SECILDI
    fireEvent.click(alan().getByRole('button', { name: 'SECILDI' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/dailies/sc01_sh01__taslak__s101/vote',
        expect.objectContaining({
          method: 'PATCH',
          body: JSON.stringify({ karar: 'SECILDI' }),
        }),
      );
    });

    // Gerekçeli RED
    fireEvent.click(alan().getByRole('button', { name: 'RED' }));
    fireEvent.change(screen.getByLabelText('sc01_sh01__taslak__s101 RED gerekçesi'), {
      target: { value: 'El anatomisi bozuk' },
    });
    fireEvent.click(alan().getByRole('button', { name: 'RED kaydet' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/dailies/sc01_sh01__taslak__s101/vote',
        expect.objectContaining({
          method: 'PATCH',
          body: JSON.stringify({ karar: 'RED', not_: 'El anatomisi bozuk' }),
        }),
      );
    });

    expect(onDegisti).toHaveBeenCalled();
  });
});

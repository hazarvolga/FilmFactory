import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { CastGallery } from './CastGallery';

describe('CastGallery 3D GLB kilitli referans aktarımı', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('__foto__ olmayan kilitli 2D referansı da /cast/object-glb image_rel_path olarak gönderir', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith('/cast')) {
        return new Response(
          JSON.stringify({
            adaylar: { characters: {}, locations: {}, objects: {}, time_of_day: {} },
            characters: [
              {
                id: 'kaptan',
                tur: 'insan',
                tur_acik: true,
                cutout_url: '/api/media/film/01_bible/referans/karakter/kaptan.cutout.png',
              },
            ],
            objects: [],
            locations: [],
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/cast/object-glb') && init?.method === 'POST') {
        return new Response(
          JSON.stringify({ ok: true, job_id: 'job-1', stream_url: '/api/jobs/job-1/stream' }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return new Response(JSON.stringify({}), { status: 200, headers: { 'Content-Type': 'application/json' } });
    });
    vi.stubGlobal('fetch', fetchMock);
    vi.stubGlobal(
      'EventSource',
      class {
        close() {}
      },
    );

    render(
      <CastGallery
        slug="film"
        tab="characters"
        autoToken={0}
        data={{
          characters: {
            kaptan: {
              tr: 'Yaşlı kaptan',
              description: 'weathered old captain',
              ref: '01_bible/referans/karakter/kaptan__kart__s42.png',
            },
          },
        }}
        emit={vi.fn()}
        notify={vi.fn()}
        onSave={vi.fn(async () => true)}
        onReload={vi.fn(async () => undefined)}
      />,
    );

    await waitFor(() => {
      expect(screen.getByRole('img', { name: 'kaptan 3B kesim (.cutout.png)' })).toBeTruthy();
    });

    await userEvent.click(screen.getByRole('button', { name: '3D .glb Üret' }));

    await waitFor(() => {
      const postCall = fetchMock.mock.calls.find(
        ([u, init]) => String(u).endsWith('/cast/object-glb') && init?.method === 'POST',
      );
      expect(postCall).toBeTruthy();
      const body = JSON.parse(String(postCall?.[1]?.body || '{}'));
      expect(body).toEqual({
        name: 'kaptan',
        group: 'characters',
        image_rel_path: '01_bible/referans/karakter/kaptan__kart__s42.png',
      });
    });
  });
});

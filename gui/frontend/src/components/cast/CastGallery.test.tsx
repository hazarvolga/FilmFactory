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

describe('CastGallery önizleme onay akışı (Faz E4)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('önizleme önce dry-run sonra belirteçle gönderir', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const json = (body: unknown) =>
        new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } });
      if (url.endsWith('/cast')) {
        return json({
          adaylar: { characters: {}, locations: {}, objects: {}, time_of_day: {} },
          characters: [{ id: 'kaptan' }],
          objects: [],
          locations: [],
        });
      }
      if (url.endsWith('/preview') && init?.method === 'POST') {
        const body = JSON.parse(String(init.body || '{}'));
        return body.dry_run
          ? json({ dry_run: true, ok: true, en: 'weathered old captain', confirm_token: 'tok' })
          : json({ en: 'weathered old captain', candidates: [] });
      }
      return json({});
    });
    vi.stubGlobal('fetch', fetchMock);
    vi.stubGlobal('EventSource', class { close() {} });

    render(
      <CastGallery
        slug="film"
        tab="characters"
        autoToken={0}
        data={{ characters: { kaptan: { tr: 'Yaşlı kaptan', description: 'weathered old captain' } } }}
        emit={vi.fn()}
        notify={vi.fn()}
        onSave={vi.fn(async () => true)}
        onReload={vi.fn(async () => undefined)}
      />,
    );

    await userEvent.click(await screen.findByRole('button', { name: 'Önizleme üret' }));

    await waitFor(() => {
      const bodies = fetchMock.mock.calls
        .filter(([u, init]) => String(u).endsWith('/cast/characters/kaptan/preview') && init?.method === 'POST')
        .map(([, init]) => JSON.parse(String(init?.body || '{}')));
      expect(bodies).toHaveLength(2);
      expect(bodies[0].dry_run).toBe(true);
      expect(bodies[0].confirm_token).toBeUndefined();
      expect(bodies[1].dry_run).toBeUndefined();
      expect(bodies[1].confirm_token).toBe('tok');
      expect(bodies[1].en).toBe('weathered old captain');
    });
  });
});

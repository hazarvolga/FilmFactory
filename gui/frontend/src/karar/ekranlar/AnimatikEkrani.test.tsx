import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AnimatikEkrani } from './AnimatikEkrani';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe('AnimatikEkrani', () => {
  it('animatik videosunu mediaUrl ile gösterir ve yeniden üretme isteğini POST /storyboard/animatic ucuna gönderir', async () => {
    const onDegisti = vi.fn();
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      const method = init?.method ?? 'GET';
      if (url === '/api/projects/gece-treni/storyboard' && method === 'GET') {
        return Promise.resolve(
          jsonResponse({
            slug: 'gece-treni',
            aspect: '21:9',
            fps: 24,
            shots: [
              {
                id: 'sc01_sh01',
                duration_s: 4.5,
                purpose: 'Açılış',
                keyframe: '03_previz/keyframes/sc01_sh01.png',
              },
              {
                id: 'sc01_sh02',
                duration_s: 3.0,
                purpose: 'Yakın plan',
                keyframe: null,
              },
            ],
            animatics: [
              {
                name: 'animatic_v1.mp4',
                rel_path: '03_previz/animatic/animatic_v1.mp4',
                mtime: 1700000000,
              },
            ],
          }),
        );
      }
      if (url === '/api/projects/gece-treni/storyboard/animatic' && method === 'POST') {
        return Promise.resolve(
          jsonResponse({
            ok: true,
            job_id: 'job-anim-1',
            stream_url: '/api/jobs/job-anim-1/stream',
          }),
        );
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<AnimatikEkrani slug="gece-treni" onDegisti={onDegisti} />);

    const video = await screen.findByLabelText('Animatik video: animatic_v1.mp4');
    expect(video.tagName).toBe('VIDEO');
    expect(video).toHaveAttribute(
      'src',
      '/api/media/gece-treni/03_previz/animatic/animatic_v1.mp4',
    );
    expect(screen.getByText('7.5 sn')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Kamera yakınlaştırma (Ken Burns)'), {
      target: { value: '1.10' },
    });
    fireEvent.change(screen.getByLabelText('Müzik dosyası (isteğe bağlı, proje içi yol)'), {
      target: { value: '06_ses/muzik/MX_tam.wav' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Animatiği yeniden üret' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/storyboard/animatic',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ zoom: 1.1, muzik_rel_path: '06_ses/muzik/MX_tam.wav' }),
        }),
      );
    });

    expect(
      await screen.findByText('Animatik üretimi başlatıldı (İş: job-anim-1).'),
    ).toBeInTheDocument();
    expect(onDegisti).toHaveBeenCalled();
  });

  it('animatik dosyası yokken boş durum uyarısı gösterir', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn<typeof fetch>(() =>
        Promise.resolve(
          jsonResponse({
            slug: 'gece-treni',
            aspect: '16:9',
            fps: 24,
            shots: [],
            animatics: [],
          }),
        ),
      ),
    );

    render(<AnimatikEkrani slug="gece-treni" />);
    expect(await screen.findByText(/Henüz 03_previz\/animatic altında/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Animatik üret' })).toBeInTheDocument();
  });
});

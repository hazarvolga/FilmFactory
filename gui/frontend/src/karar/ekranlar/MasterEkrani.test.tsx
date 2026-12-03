import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { MasterEkrani } from './MasterEkrani';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

const alan = () => within(screen.getByRole('region', { name: 'Master ekranı' }));

describe('MasterEkrani', () => {
  it('mevcut master dosyalarını listeler, video önizler, codec/çözünürlük ile upscale ve QC çalıştırır', async () => {
    const onDegisti = vi.fn();

    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      const method = init?.method ?? 'GET';

      if (url === '/api/projects/gece-treni/master' && method === 'GET') {
        return Promise.resolve(
          jsonResponse({
            slug: 'gece-treni',
            aspect: '16:9',
            default_size: '3840x2160',
            default_preset: 'youtube_4k',
            default_engine: 'realesrgan',
            default_codec: 'hevc10',
            look: 0,
            color_standard: 'Rec.709',
            target_lufs: -14,
            clips_4k: [],
            masters: [
              {
                name: 'gece-treni_4k_LOOK0.mp4',
                rel_path: '08_teslim/masters/gece-treni_4k_LOOK0.mp4',
                size_mb: 142.5,
              },
            ],
            rough_cuts: [
              {
                name: 'kaba_kurgu.mp4',
                rel_path: '05_kurgu/kaba_kurgu.mp4',
                size_mb: 48.2,
              },
            ],
            license_report_exists: true,
            license_report_md: '# Lisans',
          }),
        );
      }
      if (url === '/api/projects/gece-treni/master/upscale' && method === 'POST') {
        const body = JSON.parse(String(init?.body ?? '{}')) as { dry_run?: boolean };
        if (body.dry_run) {
          return Promise.resolve(jsonResponse({ dry_run: true, confirm_token: 'tok-upscale-1' }));
        }
        return Promise.resolve(jsonResponse({ ok: true, job_id: 'job-upscale-1' }));
      }
      if (url === '/api/projects/gece-treni/master/conform' && method === 'POST') {
        return Promise.resolve(jsonResponse({ ok: true, job_id: 'job-conform-1' }));
      }
      if (url === '/api/projects/gece-treni/master/qc' && method === 'POST') {
        return Promise.resolve(
          jsonResponse({
            ok: true,
            exit_code: 0,
            output: 'PASS: 3840x2160 | hevc10 | -14.0 LUFS | bt709',
          }),
        );
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<MasterEkrani slug="gece-treni" onDegisti={onDegisti} />);

    const video = (await screen.findByLabelText(
      'Master önizleme: gece-treni_4k_LOOK0.mp4',
    )) as HTMLVideoElement;
    expect(video.getAttribute('src')).toBe('/api/media/gece-treni/08_teslim/masters/gece-treni_4k_LOOK0.mp4');
    expect(alan().getByText(/Rec\.709 · LOOK=0/)).toBeInTheDocument();

    // Codec ve çözünürlük değiştirip upscale tetikle (GPU dry_run -> gerçek çağrı)
    fireEvent.change(alan().getByLabelText('Codec'), { target: { value: 'prores' } });
    fireEvent.change(alan().getByLabelText('Hedef Çözünürlük'), { target: { value: '3840x2160' } });
    fireEvent.click(alan().getByRole('button', { name: 'Seçili Videoyu Yükselt' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/master/upscale',
        expect.objectContaining({
          method: 'POST',
          body: expect.stringContaining('"confirm_token":"tok-upscale-1"'),
        }),
      );
    });

    // Take bazlı conform
    fireEvent.click(alan().getByRole('button', { name: '4K Master Üret (Take Bazlı)' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/master/conform',
        expect.objectContaining({ method: 'POST' }),
      );
    });

    // QC kontrolü
    fireEvent.click(alan().getByRole('button', { name: 'QC Kontrol (-14 LUFS)' }));
    expect(await screen.findByText(/PASS: 3840x2160 \| hevc10/)).toBeInTheDocument();
    expect(onDegisti).toHaveBeenCalled();
  });
});

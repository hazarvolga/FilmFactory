import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { KurguEkrani } from './KurguEkrani';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

const alan = () => within(screen.getByRole('region', { name: 'Kurgu ekranı' }));

describe('KurguEkrani', () => {
  it('kurgu önizlemesini, pickup listesini yükler ve Kilit 2 onay / geri alma ile kurgu çıkarmayı çalıştırır', async () => {
    const onDegisti = vi.fn();
    let kilitli = false;
    const pickups = [
      {
        pickup_id: 'PK-01',
        kaynak_shot: 'S01',
        coverage_turu: 'detay',
        gerekce: 'El hareketi yakın çekim',
        oncelik: 'onemli',
        hedef_sure_s: 2.5,
        durum: 'bekliyor',
      },
    ];

    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      const method = init?.method ?? 'GET';

      if (url === '/api/projects/gece-treni/edit' && method === 'GET') {
        return Promise.resolve(
          jsonResponse({
            slug: 'gece-treni',
            edit_json: {
              fps: 24,
              klipler: [{ shot: 'S01' }, { shot: 'S02' }],
              ses: [],
            },
            hareket_ready: true,
            anlar_ready: false,
            overlay_shots: ['S01'],
            exports: [
              { name: 'kaba_kurgu.mp4', rel_path: '05_kurgu/kaba_kurgu.mp4', ext: 'mp4' },
              { name: 'kaba_kurgu.edl', rel_path: '05_kurgu/kaba_kurgu.edl', ext: 'edl' },
            ],
          }),
        );
      }
      if (url === '/api/projects/gece-treni/pickup' && method === 'GET') {
        return Promise.resolve(
          jsonResponse({
            pickups,
            gecerli_durumlar: ['bekliyor', 'cekildi', 'kurguda', 'iptal'],
            gecerli_coverage_turleri: ['detay', 'reaksiyon', 'gecis'],
            gecerli_oncelikler: ['kritik', 'onemli', 'opsiyonel'],
          }),
        );
      }
      if (url === '/api/projects/gece-treni/pickup' && method === 'POST') {
        pickups.push({
          pickup_id: 'PK-02',
          kaynak_shot: 'S02',
          coverage_turu: 'reaksiyon',
          gerekce: 'Yüz ifadesi',
          oncelik: 'kritik',
          hedef_sure_s: 3,
          durum: 'bekliyor',
        });
        return Promise.resolve(jsonResponse({ pickup: pickups[1] }));
      }
      if (url === '/api/projects/gece-treni/pickup/PK-01' && method === 'PUT') {
        pickups[0].durum = 'cekildi';
        return Promise.resolve(jsonResponse({ pickup: pickups[0] }));
      }
      if (url === '/api/projects/gece-treni/approvals' && method === 'GET') {
        return Promise.resolve(
          jsonResponse({
            hat_surumu: '2.5.0',
            zorunlu: true,
            kapilar: [],
            closed_gates: [],
            warnings: [],
            keyframe: {},
            gramer: [],
            kaynak: kilitli ? { picture_lock: 'yonetmen' } : {},
          }),
        );
      }
      if (url === '/api/projects/gece-treni/approvals/picture-lock' && method === 'POST') {
        kilitli = true;
        return Promise.resolve(
          jsonResponse({
            hat_surumu: '2.5.0',
            zorunlu: true,
            kapilar: [],
            closed_gates: [],
            warnings: [],
            keyframe: {},
            gramer: [],
            kaynak: { picture_lock: 'yonetmen' },
          }),
        );
      }
      if (url === '/api/projects/gece-treni/approvals/picture-lock' && method === 'DELETE') {
        kilitli = false;
        return Promise.resolve(
          jsonResponse({
            hat_surumu: '2.5.0',
            zorunlu: true,
            kapilar: [],
            closed_gates: [],
            warnings: [],
            keyframe: {},
            gramer: [],
            kaynak: {},
          }),
        );
      }
      if (url === '/api/projects/gece-treni/edit/rough' && method === 'POST') {
        return Promise.resolve(jsonResponse({ ok: true, job_id: 'job-rough-1' }));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<KurguEkrani slug="gece-treni" onDegisti={onDegisti} />);

    expect(await screen.findByText('2 klip')).toBeInTheDocument();
    const video = alan().getByLabelText('Kurgu önizleme: kaba_kurgu.mp4') as HTMLVideoElement;
    expect(video.getAttribute('src')).toBe('/api/media/gece-treni/05_kurgu/kaba_kurgu.mp4');
    expect(alan().getByText('PK-01')).toBeInTheDocument();

    // Kaba kurgu tetikle
    fireEvent.click(alan().getByRole('button', { name: 'Kaba Kurgu + EDL/FCPXML' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/edit/rough',
        expect.objectContaining({ method: 'POST' }),
      );
    });

    // Kilit 2 onayla
    fireEvent.change(alan().getByLabelText('Resim kilidi onay notu'), {
      target: { value: 'Kesim ve ritim tamam' },
    });
    fireEvent.click(alan().getByRole('button', { name: 'Resim Kilidini Onayla' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/approvals/picture-lock',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ note: 'Kesim ve ritim tamam' }),
        }),
      );
    });
    expect(await screen.findByRole('button', { name: 'Resim Kilidini Geri Al' })).toBeInTheDocument();

    // Kilit 2 geri al
    fireEvent.click(alan().getByRole('button', { name: 'Resim Kilidini Geri Al' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/approvals/picture-lock',
        expect.objectContaining({ method: 'DELETE' }),
      );
    });

    // Pickup ekle ve durum güncelle
    fireEvent.change(alan().getByLabelText('Kaynak plan'), { target: { value: 'S02' } });
    fireEvent.change(alan().getByLabelText('Pickup gerekçesi'), { target: { value: 'Yüz ifadesi' } });
    fireEvent.click(alan().getByRole('button', { name: 'Pickup Ekle' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/pickup',
        expect.objectContaining({ method: 'POST' }),
      );
    });

    fireEvent.change(alan().getByLabelText('PK-01 durumu'), { target: { value: 'cekildi' } });
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/pickup/PK-01',
        expect.objectContaining({
          method: 'PUT',
          body: JSON.stringify({ durum: 'cekildi' }),
        }),
      );
    });
    expect(onDegisti).toHaveBeenCalled();
  });

  it('Resim Kilidini Onayla not boşken etkindir ve tıklanınca boş notla istek gönderir', async () => {
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      const method = init?.method ?? 'GET';
      if (url.endsWith('/approvals/picture-lock') && method === 'POST') {
        return Promise.resolve(jsonResponse({ kapilar: [], closed_gates: [], warnings: [], keyframe: {}, gramer: [], kaynak: { picture_lock: 'yonetmen' } }));
      }
      if (url.endsWith('/approvals')) {
        return Promise.resolve(jsonResponse({ kapilar: [], closed_gates: [], warnings: [], keyframe: {}, gramer: [], kaynak: {} }));
      }
      if (url.endsWith('/pickup')) {
        return Promise.resolve(jsonResponse({ pickups: [], gecerli_durumlar: [], gecerli_coverage_turleri: [], gecerli_oncelikler: [] }));
      }
      if (url.endsWith('/edit')) {
        return Promise.resolve(jsonResponse({ slug: 'gece-treni', edit_json: { fps: 24, klipler: [{ shot: 'S01' }], ses: [] }, hareket_ready: false, anlar_ready: false, overlay_shots: [], exports: [] }));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<KurguEkrani slug="gece-treni" />);
    const onayla = await alan().findByRole('button', { name: 'Resim Kilidini Onayla' });
    expect(onayla).toBeEnabled();
    fireEvent.click(onayla);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/approvals/picture-lock',
        expect.objectContaining({ method: 'POST', body: JSON.stringify({ note: '' }) }),
      );
    });
  });
});

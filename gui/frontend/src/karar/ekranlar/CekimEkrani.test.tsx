import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { CekimEkrani } from './CekimEkrani';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

const ORNEK_SB = {
  slug: 'gece-treni',
  aspect: '16:9',
  fps: 24,
  shots: [
    {
      id: 'sc01_sh01',
      priority: 'HERO',
      engine: 'h3',
      duration_s: 3.5,
      purpose: 'Peron geniş açı',
      keyframe: '03_previz/keyframes/sc01_sh01.png',
    },
    {
      id: 'sc01_sh02',
      priority: 'ESSENTIAL',
      engine: 'blender',
      duration_s: 4.0,
      purpose: '3B tren geçişi',
      keyframe: null,
    },
  ],
};

describe('CekimEkrani', () => {
  it('motor değişimini PATCH /meta ile kaydeder, H3 ve Blender çekimlerini dry-run -> start ile başlatır ve kuyruğa ekler', async () => {
    const onDegisti = vi.fn();
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      const method = init?.method ?? 'GET';

      if (url === '/api/projects/gece-treni/storyboard' && method === 'GET') {
        return Promise.resolve(jsonResponse(ORNEK_SB));
      }
      if (url === '/api/queue' && method === 'GET') {
        return Promise.resolve(
          jsonResponse({
            items: [{ id: 1, ad: 'eski iş', durum: 'bekliyor', tahmin_dk: 12 }],
            pending_minutes: 12,
          }),
        );
      }
      if (url === '/api/projects/gece-treni/blender/status' && method === 'GET') {
        return Promise.resolve(
          jsonResponse({ ok: true, available: true, version: '4.3.2' }),
        );
      }
      if (url === '/api/projects/gece-treni/shots/sc01_sh01/meta' && method === 'PATCH') {
        return Promise.resolve(
          jsonResponse({
            ok: true,
            storyboard: {
              ...ORNEK_SB,
              shots: [{ ...ORNEK_SB.shots[0], engine: 'kod' }, ORNEK_SB.shots[1]],
            },
          }),
        );
      }
      if (url === '/api/projects/gece-treni/shoot/dry-run' && method === 'POST') {
        return Promise.resolve(
          jsonResponse({
            ok: true,
            gates_ok: true,
            layer: 'orta',
            layer_resolution: '960x544',
            layer_steps: 6,
            planned_count: 1,
            existing_skipped_count: 0,
            estimated_minutes: 6.0,
            confirm_token: 'tok-h3-1',
            stdout: 'Planlandı: sc01_sh01',
          }),
        );
      }
      if (url === '/api/projects/gece-treni/shoot/start' && method === 'POST') {
        return Promise.resolve(jsonResponse({ ok: true, job_id: 'job-h3-1' }));
      }
      if (url === '/api/projects/gece-treni/shoot/blender/dry-run' && method === 'POST') {
        return Promise.resolve(
          jsonResponse({
            ok: true,
            plan: 'sc01_sh02',
            motor: 'eevee',
            codec: 'h264',
            kare: 96,
            resolution: '1920x1080',
            estimated_minutes: 2.5,
            confirm_token: 'tok-bl-1',
            stdout: 'Blender önizleme tamam',
          }),
        );
      }
      if (url === '/api/projects/gece-treni/shoot/blender/start' && method === 'POST') {
        return Promise.resolve(jsonResponse({ ok: true, job_id: 'job-bl-1' }));
      }
      if (url === '/api/queue/items' && method === 'POST') {
        return Promise.resolve(
          jsonResponse({
            ok: true,
            queue: {
              items: [
                { id: 1, ad: 'eski iş', durum: 'bekliyor', tahmin_dk: 12 },
                { id: 2, ad: 'gece-treni · toplu çekim (orta)', durum: 'bekliyor', tahmin_dk: 15 },
              ],
              pending_minutes: 27,
            },
          }),
        );
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<CekimEkrani slug="gece-treni" onDegisti={onDegisti} />);

    // Blender sürümü ve kuyruk satırı yüklenir
    expect(await screen.findByText('4.3.2')).toBeInTheDocument();
    expect(screen.getByText(/eski iş/)).toBeInTheDocument();

    // Katman seçimi: orta -> H3 Toplu Çekim Önizle -> Başlat
    fireEvent.change(screen.getByLabelText('H3 Çekim Katmanı'), {
      target: { value: 'orta' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'H3 Toplu Çekim Önizle' }));
    const h3BaslatBtn = await screen.findByRole('button', { name: 'H3 Çekimi Başlat' });
    fireEvent.click(h3BaslatBtn);

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/shoot/start',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ katman: 'orta', adim: 6, confirm_token: 'tok-h3-1' }),
        }),
      );
    });

    // Plan motorunu kod olarak değiştir
    fireEvent.change(screen.getByLabelText('sc01_sh01 motoru'), {
      target: { value: 'kod' },
    });
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/shots/sc01_sh01/meta',
        expect.objectContaining({
          method: 'PATCH',
          body: JSON.stringify({ engine: 'kod' }),
        }),
      );
    });

    // Blender tekil çekim önizle -> başlat
    fireEvent.click(screen.getByRole('button', { name: 'Blender Önizle' }));
    const blBaslatBtn = await screen.findByRole('button', { name: 'Blender Çekimini Başlat' });
    fireEvent.click(blBaslatBtn);

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/shoot/blender/start',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({
            plan: 'sc01_sh02',
            motor: 'eevee',
            codec: 'h264',
            confirm_token: 'tok-bl-1',
          }),
        }),
      );
    });

    // Gece kuyruğuna ekle
    fireEvent.click(within(screen.getByRole('region', { name: 'Çekim çalışma alanı' })).getByRole('button', { name: 'Gece Kuyruğuna Ekle' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/queue/items',
        expect.objectContaining({ method: 'POST' }),
      );
    });

    expect(onDegisti).toHaveBeenCalled();
  });

  it('kapılar açıkken brief uyarısı hata kutusunda değil, engellemeyen bildirim olarak görünür', async () => {
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      const method = init?.method ?? 'GET';
      if (url === '/api/projects/gece-treni/storyboard' && method === 'GET') return Promise.resolve(jsonResponse(ORNEK_SB));
      if (url === '/api/queue' && method === 'GET') return Promise.resolve(jsonResponse({ items: [], pending_minutes: 0 }));
      if (url === '/api/projects/gece-treni/blender/status') return Promise.resolve(jsonResponse({ ok: true, available: false }));
      if (url === '/api/projects/gece-treni/shoot/dry-run' && method === 'POST') {
        return Promise.resolve(jsonResponse({
          ok: true, gates_ok: true, layer: 'orta', layer_resolution: '960x544', layer_steps: 6,
          planned_count: 1, existing_skipped_count: 0, estimated_minutes: 6, confirm_token: 'tok',
          brief_gate_error: 'Brief anlatımı henüz yazılmadı.',
        }));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<CekimEkrani slug="gece-treni" />);
    fireEvent.click(await screen.findByRole('button', { name: 'H3 Toplu Çekim Önizle' }));
    const mesaj = await screen.findByText('Brief anlatımı henüz yazılmadı.');
    expect(screen.getByText('Kapılar açık')).toBeInTheDocument();
    expect(mesaj).not.toHaveClass('bad-kutu');
    expect(mesaj).toHaveAttribute('role', 'status');
  });
});

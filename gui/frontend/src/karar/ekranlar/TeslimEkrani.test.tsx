import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { TeslimEkrani } from './TeslimEkrani';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

const alan = () => within(screen.getByRole('region', { name: 'Teslim ekranı' }));

describe('TeslimEkrani', () => {
  it('üretim kapıları, lisans, altyazı üretimi/indirme ve sosyal taslak akışını çalıştırır', async () => {
    const onDegisti = vi.fn();

    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      const method = init?.method ?? 'GET';

      if (url === '/api/projects/gece-treni/kapilar' && method === 'GET') {
        return Promise.resolve(
          jsonResponse({
            durum: 'uyari',
            hazir: true,
            script_gate: { durum: 'ok', maddeler: [], blok_sayisi: 0, uyari_sayisi: 0, ok_sayisi: 4 },
            look_gate: { durum: 'ok', maddeler: [], blok_sayisi: 0, uyari_sayisi: 0, ok_sayisi: 3 },
            production_gate: {
              durum: 'uyari',
              maddeler: [{ id: 'p1', ad: 'Taslak take', durum: 'uyari', detay: '1 plan orta katmanda' }],
              blok_sayisi: 0,
              uyari_sayisi: 1,
              ok_sayisi: 5,
            },
            editorial_gate: { durum: 'ok', maddeler: [], blok_sayisi: 0, uyari_sayisi: 0, ok_sayisi: 3 },
          }),
        );
      }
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
            masters: [{ name: 'final_4k.mp4', rel_path: '08_teslim/masters/final_4k.mp4' }],
            license_report_exists: false,
            license_report_md: '',
          }),
        );
      }
      if (url === '/api/projects/gece-treni/license/report' && method === 'POST') {
        return Promise.resolve(
          jsonResponse({
            ok: true,
            has_critical: false,
            master: {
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
              masters: [{ name: 'final_4k.mp4', rel_path: '08_teslim/masters/final_4k.mp4' }],
              license_report_exists: true,
              license_report_md: '# LICENSE REPORT\nDurum: Temiz',
            },
          }),
        );
      }
      if (url === '/api/projects/gece-treni/subtitles' && method === 'GET') {
        return Promise.resolve(
          jsonResponse({
            hazir: true,
            kaynak_dil: 'tr',
            diller: ['tr', 'en'],
            satir_sayisi: 12,
            dosyalar: [],
          }),
        );
      }
      if (url === '/api/projects/gece-treni/subtitles' && method === 'POST') {
        return Promise.resolve(
          jsonResponse({
            ok: true,
            hazir: true,
            kaynak_dil: 'tr',
            diller: ['tr', 'en'],
            satir_sayisi: 12,
            uyarilar: [],
            dosyalar: [
              { name: 'gece-treni.tr.srt', rel_path: '08_teslim/altyazi/gece-treni.tr.srt', mtime: 100 },
            ],
          }),
        );
      }
      if (url === '/api/projects/gece-treni/sosyal/hazirlik' && method === 'GET') {
        return Promise.resolve(
          jsonResponse({
            on_kosullar: [],
            govde: 'Gece Treni kısa film yayında.',
            master: '08_teslim/masters/final_4k.mp4',
            onerilen_kind: 'video',
          }),
        );
      }
      if (url === '/api/sosyal/hesaplar' && method === 'GET') {
        return Promise.resolve(
          jsonResponse({
            hesaplar: [{ id: 7, platform: 'YouTube', ad: 'AffeXFILM' }],
          }),
        );
      }
      if (url === '/api/projects/gece-treni/sosyal/taslak' && method === 'POST') {
        return Promise.resolve(
          jsonResponse({
            ok: true,
            dry_run: false,
            taslak: { id: 99, durum: 'draft' },
          }),
        );
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<TeslimEkrani slug="gece-treni" onDegisti={onDegisti} />);

    // Üretim kapıları raporu görünüyor ve /api/sosyal/hesaplar açılışta çağrılmıyor
    expect(await screen.findByText('1 plan orta katmanda')).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalledWith('/api/sosyal/hesaplar', expect.anything());

    // Lisans raporu oluştur
    fireEvent.click(alan().getByRole('button', { name: 'Lisans Raporu Oluştur / Yenile' }));
    expect(await screen.findByText(/Durum: Temiz/)).toBeInTheDocument();

    // Altyazı üret ve indirme bağlantısını doğrula
    fireEvent.click(alan().getByRole('button', { name: 'Altyazı Üret' }));
    const indirLink = await screen.findByRole('link', { name: 'İndir' });
    expect(indirLink.getAttribute('href')).toBe('/api/media/gece-treni/08_teslim/altyazi/gece-treni.tr.srt');
    expect(indirLink.getAttribute('download')).toBe('gece-treni.tr.srt');

    // Sosyal hesapları getir ve onaylı taslak oluştur
    fireEvent.click(alan().getByRole('button', { name: 'Hesapları Getir' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith('/api/sosyal/hesaplar', expect.anything());
    });
    fireEvent.click(
      alan().getByLabelText("Bu taslağı Sosyal Merkez'e göndermeyi onaylıyorum (yönetmen)"),
    );
    fireEvent.click(alan().getByRole('button', { name: 'Taslak Oluştur' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/sosyal/taslak',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({
            hesap_id: 7,
            kind: 'video',
            govde: 'Gece Treni kısa film yayında.',
            dry_run: false,
            onay: true,
          }),
        }),
      );
    });
    expect(onDegisti).toHaveBeenCalled();
  });
});

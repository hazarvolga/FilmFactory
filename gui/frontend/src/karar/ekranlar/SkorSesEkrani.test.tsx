import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { SkorSesEkrani } from './SkorSesEkrani';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

const alan = () => within(screen.getByRole('region', { name: 'Skor ve ses ekranı' }));

describe('SkorSesEkrani', () => {
  it('müzik adaylarını oynatır, tema onayı verir, aday seçer ve miks/LUFS ölçümü yapar', async () => {
    const onDegisti = vi.fn();
    let seciliDosya: string | null = null;

    const musicBody = () => ({
      slug: 'gece-treni',
      fsq_available: false,
      mx_tam_rel: '06_ses/mx_tam.wav',
      mx_sculpted_rel: null,
      score_plan_present: true,
      cues: [
        {
          id: '1M1',
          tema: 'A',
          sahne: 'Açılış',
          gorev: 'Gerilimli açılış motifi',
          giris: 0,
          cikis: 30,
          bpm: 112,
          meter: '4/4',
          keyscale: 'D minor',
          hit: [],
          vo: [],
          secili: seciliDosya,
          maket: null,
          adaylar: [
            {
              rel_path: '06_ses/cues/1M1_aday1.wav',
              name: '1M1_aday1.wav',
              exists: true,
              selected: seciliDosya === '06_ses/cues/1M1_aday1.wav',
              puan: 88,
              sure: 30,
              bpm: 112,
              tempo_sapma_pct: 0.4,
              hit_hata_ms: null,
              ton: 'D minor',
              ton_uyumu: true,
              lufs: -15.2,
              lra: 6.1,
              tp: -1.2,
              vo_band_orani: 0.2,
              seed: 42,
            },
          ],
        },
      ],
    });

    const audioBody = {
      slug: 'gece-treni',
      sound: { items: [] },
      sfx_items: [
        {
          id: 'sfx_ray',
          not_tr: 'Tren ray gıcırtısı',
          prompt: 'train rail screech',
          rol: 'effects',
          sure: 2.5,
          gain_db: -6,
          yerlesim: [{ at: 4, sure: 2.5 }],
          kaynak: 'acestep',
          out: '06_ses/sfx/ray.wav',
          rel_path: '06_ses/sfx/ray.wav',
        },
      ],
      timeline: { katmanlar: [], toplam_sn: 30 },
      mix_plan: { sure: 30, katmanlar: [] },
      mix_renders: [{ name: 'mix_v1.wav', rel_path: '06_ses/mix/mix_v1.wav' }],
      latest_mix_rel: '06_ses/mix/mix_v1.wav',
      stems: [{ name: 'MX.wav', rel_path: '06_ses/stems/MX.wav' }],
      vo_files: [{ name: 'vo_01.wav', rel_path: '06_ses/vo/vo_01.wav' }],
    };

    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      const method = init?.method ?? 'GET';

      if (url === '/api/projects/gece-treni/music' && method === 'GET') {
        return Promise.resolve(jsonResponse(musicBody()));
      }
      if (url === '/api/projects/gece-treni/audio' && method === 'GET') {
        return Promise.resolve(jsonResponse(audioBody));
      }
      if (url === '/api/projects/gece-treni/approvals' && method === 'GET') {
        return Promise.resolve(
          jsonResponse({
            hat_surumu: '2.5.0',
            zorunlu: true,
            kapilar: [{ ad: 'tema A', sorun: 'onay yok' }],
            closed_gates: [{ ad: 'tema A', sorun: 'onay yok' }],
            warnings: [],
            keyframe: {},
            gramer: [],
            kaynak: {},
          }),
        );
      }
      if (url === '/api/projects/gece-treni/approvals/tema' && method === 'POST') {
        return Promise.resolve(
          jsonResponse({
            hat_surumu: '2.5.0',
            zorunlu: true,
            kapilar: [{ ad: 'tema A', sorun: '' }],
            closed_gates: [],
            warnings: [],
            keyframe: {},
            gramer: [],
            kaynak: { tema: { A: 'yonetmen' } },
          }),
        );
      }
      if (url === '/api/projects/gece-treni/music/cues/1M1/select' && method === 'POST') {
        seciliDosya = '06_ses/cues/1M1_aday1.wav';
        return Promise.resolve(jsonResponse({ ok: true, output: 'secildi', music: musicBody() }));
      }
      if (url === '/api/projects/gece-treni/audio/measure' && method === 'POST') {
        return Promise.resolve(
          jsonResponse({
            ok: true,
            measurement: { input_i: -14.1, input_tp: -1.1 },
            raw: 'Integrated: -14.1 LUFS | True Peak: -1.1 dBTP',
          }),
        );
      }
      if (url === '/api/projects/gece-treni/audio/mix/render' && method === 'POST') {
        return Promise.resolve(jsonResponse({ ok: true, output: 'Miks tamam', audio: audioBody }));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<SkorSesEkrani slug="gece-treni" onDegisti={onDegisti} />);

    expect(await screen.findByText('1M1_aday1.wav')).toBeInTheDocument();
    const audioEl = alan().getByLabelText('Müzik adayı: 1M1_aday1.wav') as HTMLAudioElement;
    expect(audioEl.getAttribute('src')).toBe('/api/media/gece-treni/06_ses/cues/1M1_aday1.wav');
    expect(alan().getByText('Tren ray gıcırtısı')).toBeInTheDocument();
    expect(alan().getByText('vo_01.wav')).toBeInTheDocument();

    // Tema onayla
    fireEvent.change(alan().getByLabelText('Tema onay notu'), {
      target: { value: 'Tema A gerilimi doğru' },
    });
    fireEvent.click(alan().getByRole('button', { name: 'Tema A Onayla' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/approvals/tema',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ tema: 'A', note: 'Tema A gerilimi doğru' }),
        }),
      );
    });

    // Aday seç
    fireEvent.click(alan().getByRole('button', { name: 'Seç' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/music/cues/1M1/select',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ dosya: '06_ses/cues/1M1_aday1.wav' }),
        }),
      );
    });

    // EBU R128 / LUFS ölç
    fireEvent.click(alan().getByRole('button', { name: 'EBU R128 / LUFS Ölç' }));
    expect(await screen.findByText(/Integrated: -14.1 LUFS/)).toBeInTheDocument();

    // Miks render
    fireEvent.click(alan().getByRole('button', { name: 'Miks Render' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/audio/mix/render',
        expect.objectContaining({ method: 'POST' }),
      );
    });
    expect(onDegisti).toHaveBeenCalled();
  });

  it('Tema A Onayla not boşken etkindir ve tıklanınca boş notla istek gönderir', async () => {
    const cue = { id: '1M1', tema: 'A', sahne: 'Açılış', gorev: 'Açılış', giris: 0, cikis: 30, bpm: 112, meter: '4/4', keyscale: 'D minor', hit: [], vo: [], secili: null, maket: null, adaylar: [] };
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      const method = init?.method ?? 'GET';
      if (url.endsWith('/music') && method === 'GET') {
        return Promise.resolve(jsonResponse({ slug: 'gece-treni', fsq_available: false, mx_tam_rel: null, mx_sculpted_rel: null, score_plan_present: true, cues: [cue] }));
      }
      if (url.endsWith('/audio') && method === 'GET') {
        return Promise.resolve(jsonResponse({ slug: 'gece-treni', sound: { items: [] }, sfx_items: [], timeline: { katmanlar: [], toplam_sn: 30 }, mix_plan: { sure: 30, katmanlar: [] }, mix_renders: [], latest_mix_rel: null, stems: [], vo_files: [] }));
      }
      if (url.endsWith('/approvals') && method === 'GET') {
        return Promise.resolve(jsonResponse({ zorunlu: true, kapilar: [{ ad: 'tema A', sorun: 'onay yok' }], closed_gates: [{ ad: 'tema A', sorun: 'onay yok' }], warnings: [], keyframe: {}, gramer: [], kaynak: {} }));
      }
      if (url.endsWith('/approvals/tema') && method === 'POST') {
        return Promise.resolve(jsonResponse({ zorunlu: true, kapilar: [], closed_gates: [], warnings: [], keyframe: {}, gramer: [], kaynak: { tema: { A: 'yonetmen' } } }));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<SkorSesEkrani slug="gece-treni" />);
    const onayla = await alan().findByRole('button', { name: 'Tema A Onayla' });
    expect(onayla).toBeEnabled();
    fireEvent.click(onayla);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/approvals/tema',
        expect.objectContaining({ method: 'POST', body: JSON.stringify({ tema: 'A', note: '' }) }),
      );
    });
  });
});

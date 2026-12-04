import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { StoryboardEkrani } from './StoryboardEkrani';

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
      scene: 1,
      priority: 'HERO',
      engine: 'h3',
      size: 'wide',
      angle: 'eye-level',
      move: 'dolly in',
      duration_s: 3.5,
      purpose: 'İstasyon açılışı',
      emotion: 'gerilim',
      start_state: 'yağmurlu peron',
      action: 'tren yaklaşır',
      keyframe: '03_previz/keyframes/sc01_sh01__taslak__01.png',
      keyframe_size: '640x384',
      keyframe_layer: 'taslak',
      candidates: [
        {
          rel_path: '03_previz/keyframes/sc01_sh01__taslak__01.png',
          name: 'sc01_sh01__taslak__01.png',
          active: true,
        },
        {
          rel_path: '03_previz/keyframes/sc01_sh01__taslak__02.png',
          name: 'sc01_sh01__taslak__02.png',
          active: false,
        },
      ],
      gates: { bakis_yonu: true, anatomi: true, fizik: false },
      approval_status: 'eksik',
      latest_kod_mp4: null, kod_take_count: 0, props: [], characters: [],
    },
  ],
  aspect_specs: { keyframe_res: '1344x768', master_res: '3840x2160' },
  continuity_options: { locations: [], objects: [], characters: [] },
  boards: [{ name: 'storyboard_p1.png', rel_path: '03_previz/storyboard_p1.png' }],
  animatics: [],
};

const ORNEK_NIYET = {
  zorunlu: true,
  shots: [
    {
      id: 'sc01_sh01',
      card: {
        soz: 'Tren sisin içinden perona yaklaşır.',
        plan_turu: 'takip',
        asil_an: 'Farların görünmesi',
        baslangic: 'Boş peron',
        bitis: 'Tren durur',
        ses_olayi: 'Ray sesi',
      },
      question: '',
      state: 'onaysiz',
      two_frame: true,
      end_keyframe: null,
      end_prompt: '',
      end_candidates: [],
      fps: 24,
      chain_from: null,
      prev_id: null,
    },
  ],
  niyet_gate: null,
};

describe('StoryboardEkrani', () => {
  it('eski Studio storyboard yapısı: üçlü izleme alanı (ilk kare · önizleme · son kare), plan kartı, keyframe katmanı', async () => {
    vi.stubGlobal('fetch', vi.fn<typeof fetch>((input) => {
      const url = String(input);
      if (url.endsWith('/storyboard')) return Promise.resolve(jsonResponse(ORNEK_SB));
      if (url.endsWith('/intent')) return Promise.resolve(jsonResponse(ORNEK_NIYET));
      if (url.endsWith('/dailies')) return Promise.resolve(jsonResponse({ groups: [] }));
      return Promise.resolve(jsonResponse({}));
    }));
    const onPlanSec = vi.fn();
    render(<StoryboardEkrani slug="gece-treni" onPlanSec={onPlanSec} />);
    expect(await screen.findByText('1 · İlk Kare')).toBeInTheDocument();
    expect(screen.getByText('3 · Son Kare (FLF2V)')).toBeInTheDocument();
    expect(screen.getByAltText('sc01_sh01 ilk kare')).toHaveAttribute('src', expect.stringContaining('sc01_sh01__taslak__01.png'));
    expect(screen.getByRole('button', { name: 'sc01_sh01 ayrintisini ac' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Bakış Yönü/ })).toBeInTheDocument();
    expect(screen.getByLabelText('sc01_sh01 keyframe katmanı')).toHaveValue('taslak');
    fireEvent.click(screen.getByRole('button', { name: 'sc01_sh01 ayrintisini ac' }));
    expect(onPlanSec).toHaveBeenCalledWith('sc01_sh01');
  });

  it('pafta önizlemesini yükler; keyframe adayı seçimi, niyet onayı ve Kilit 1 onay/geri alma uçlarını çağırır', async () => {
    const onDegisti = vi.fn();
    let kilitOnayli = false;

    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      const method = init?.method ?? 'GET';

      if (url === '/api/projects/gece-treni/storyboard' && method === 'GET') {
        return Promise.resolve(jsonResponse(ORNEK_SB));
      }
      if (url === '/api/projects/gece-treni/intent' && method === 'GET') {
        return Promise.resolve(jsonResponse(ORNEK_NIYET));
      }
      if (url.endsWith('/dailies')) return Promise.resolve(jsonResponse({ groups: [] }));
      if (url === '/api/projects/gece-treni/approvals' && method === 'GET') {
        return Promise.resolve(
          jsonResponse({
            zorunlu: true,
            kapilar: [{ ad: 'storyboard', sorun: kilitOnayli ? '' : 'Onay bekliyor' }],
          }),
        );
      }
      if (url === '/api/projects/gece-treni/shots/sc01_sh01/gate' && method === 'PATCH') {
        return Promise.resolve(
          jsonResponse({
            ok: true,
            shot_id: 'sc01_sh01',
            storyboard: {
              ...ORNEK_SB,
              shots: [
                {
                  ...ORNEK_SB.shots[0],
                  keyframe: '03_previz/keyframes/sc01_sh01__taslak__02.png',
                  candidates: ORNEK_SB.shots[0].candidates.map((c) => ({
                    ...c,
                    active: c.rel_path.endsWith('02.png'),
                  })),
                },
              ],
            },
          }),
        );
      }
      if (url === '/api/projects/gece-treni/approvals/niyet' && method === 'POST') {
        return Promise.resolve(
          jsonResponse({
            ...ORNEK_NIYET,
            shots: [{ ...ORNEK_NIYET.shots[0], state: 'ok' }],
          }),
        );
      }
      if (url === '/api/projects/gece-treni/approvals/storyboard' && method === 'POST') {
        kilitOnayli = true;
        return Promise.resolve(
          jsonResponse({
            zorunlu: true,
            kapilar: [{ ad: 'storyboard', sorun: '' }],
          }),
        );
      }
      if (url === '/api/projects/gece-treni/approvals/storyboard' && method === 'DELETE') {
        kilitOnayli = false;
        return Promise.resolve(
          jsonResponse({
            zorunlu: true,
            kapilar: [{ ad: 'storyboard', sorun: 'Onay bekliyor' }],
          }),
        );
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<StoryboardEkrani slug="gece-treni" onDegisti={onDegisti} />);

    // Pafta önizlemesi mediaUrl ile gelir
    const paftaImg = await screen.findByAltText('storyboard_p1.png');
    expect(paftaImg).toHaveAttribute(
      'src',
      '/api/media/gece-treni/03_previz/storyboard_p1.png',
    );

    // İkinci keyframe adayını seç (eski kartın aday seçicisi)
    fireEvent.click(await screen.findByRole('combobox', { name: /sc01_sh01 aktif keyframe/ }));
    fireEvent.click(await screen.findByRole('option', { name: 'sc01_sh01__taslak__02.png' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/shots/sc01_sh01/gate',
        expect.objectContaining({
          method: 'PATCH',
          body: JSON.stringify({ keyframe: '03_previz/keyframes/sc01_sh01__taslak__02.png' }),
        }),
      );
    });

    // Plan niyetini onayla (eski ayrıntı panelindeki niyet kartı)
    fireEvent.change(await screen.findByLabelText('Niyet onay notu'), {
      target: { value: 'Plan niyeti uygun' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Niyeti onayla' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/approvals/niyet',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ shot_id: 'sc01_sh01', note: 'Plan niyeti uygun' }),
        }),
      );
    });

    // Kilit 1 (Storyboard) onayı ver ve geri al
    fireEvent.change(screen.getByLabelText('Storyboard onay notu'), {
      target: { value: 'Kareler onaylandı' },
    });
    fireEvent.click(screen.getByRole('button', { name: "Storyboard'u onayla (Kilit 1)" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/approvals/storyboard',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ note: 'Kareler onaylandı' }),
        }),
      );
    });

    const geriAlBtn = await screen.findByRole('button', { name: 'Kilit 1 onayını geri al' });
    fireEvent.click(geriAlBtn);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/approvals/storyboard',
        expect.objectContaining({ method: 'DELETE' }),
      );
    });

    expect(onDegisti).toHaveBeenCalled();
  });

  it("Storyboard'u onayla (Kilit 1) not boşken etkindir ve tıklanınca boş notla istek gönderir", async () => {
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      const method = init?.method ?? 'GET';
      if (url === '/api/projects/gece-treni/storyboard' && method === 'GET') return Promise.resolve(jsonResponse(ORNEK_SB));
      if (url === '/api/projects/gece-treni/intent' && method === 'GET') return Promise.resolve(jsonResponse(ORNEK_NIYET));
      if (url === '/api/projects/gece-treni/approvals' && method === 'GET') {
        return Promise.resolve(jsonResponse({ zorunlu: true, kapilar: [{ ad: 'storyboard', sorun: 'Onay bekliyor' }] }));
      }
      if (url === '/api/projects/gece-treni/approvals/storyboard' && method === 'POST') {
        return Promise.resolve(jsonResponse({ zorunlu: true, kapilar: [{ ad: 'storyboard', sorun: '' }] }));
      }
      if (url.endsWith('/dailies')) return Promise.resolve(jsonResponse({ groups: [] }));
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<StoryboardEkrani slug="gece-treni" />);
    const onayla = await screen.findByRole('button', { name: "Storyboard'u onayla (Kilit 1)" });
    expect(onayla).toBeEnabled();
    fireEvent.click(onayla);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/approvals/storyboard',
        expect.objectContaining({ method: 'POST', body: JSON.stringify({ note: '' }) }),
      );
    });
  });
});

import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { PilotYaniti } from './api';
import { KararOdasi } from './KararOdasi';

const EKRANLAR: Record<string, string> = {
  '1': 'Başlangıç',
  '2': 'Hikâye',
  '3': 'Look',
  '4': 'Kimlikler',
  '5': 'Storyboard',
  '6': 'Animatik',
  '7': 'Çekim',
  '8': 'Dailies',
  '9': 'Kurgu',
  '10': 'Skor ve ses',
  '11': 'Master',
  '12': 'Teslim',
};

function ornekYanit(ek: Partial<PilotYaniti> = {}): PilotYaniti {
  return {
    pilot: {
      durum: 'karar_bekliyor',
      adim: 'sinopsis',
      karar: 'sinopsis',
      sor: [],
      gecmis: [],
      uyarilar: [],
      teslim: null,
      son_hata: null,
    },
    omurga: {
      adimlar: [
        { id: 'temel', ad: 'Temel bilgiler', durum: 'gecti', ekran: 1 },
        { id: 'anlatim', ad: 'Brief', durum: 'gecti', ekran: 2 },
        { id: 'sinopsis', ad: 'Sinopsis', durum: 'bekliyor', ekran: 2 },
        { id: 'look_oneri', ad: 'Look önerisi', durum: 'bekliyor', ekran: 3 },
      ],
      siradaki: 'sinopsis',
      kip: 'otomatik',
    },
    ekranlar: EKRANLAR,
    karar_verisi: { metin: 'Kaptan haritaya eğilir.' },
    ...ek,
  };
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

/** "N iş sırada" sayacının /api/queue ve /api/jobs okumaları, sıralı fetch sahtelerini tüketmesin. */
function sayacSusturucu(asil: typeof fetch): typeof fetch {
  return ((girdi, ayar) => {
    const url = String(girdi);
    if (url === '/api/queue') return Promise.resolve(jsonResponse({ items: [], pending_minutes: 0 }));
    if (url === '/api/jobs') return Promise.resolve(jsonResponse({ jobs: [] }));
    return asil(girdi, ayar);
  }) as typeof fetch;
}

/** Film Proje özeti ile açılır; şeritteki sıradaki ekran düğmesi çalışma alanına geçirir. */
function ozettenCik() {
  const serit = screen.getByRole('navigation', { name: 'Ekranlar' });
  const simdi = serit.querySelector('[aria-current="step"]') as HTMLElement;
  fireEvent.click(simdi);
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe('KararOdasi', () => {
  it('slug null iken varsayılan olarak Projeler ekranını ve 3 ana sekmeyi gösterir', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn<typeof fetch>().mockResolvedValueOnce(jsonResponse({ projects: [] })),
    );

    render(<KararOdasi slug={null} baslangicSayfa="projeler" />);

    expect(screen.getByRole('button', { name: 'Pano' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Projeler' })).toHaveAttribute('aria-current', 'page');
    expect(screen.getByRole('button', { name: 'Kurulum' })).toBeInTheDocument();
    expect(await screen.findByText(/Yeni film oluştur/i)).toBeInTheDocument();
  });

  it('slug null iken mevcut projeleri listeler ve Projeyi aç tıklanınca filmi açar', async () => {
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(
        jsonResponse({
          projects: [{ slug: 'deneme-sinopsis', title: 'Gece Istasyonu', current_stage: '1 Hikaye' }],
        }),
      )
      .mockResolvedValueOnce(jsonResponse(ornekYanit()));
    vi.stubGlobal('fetch', sayacSusturucu(fetchMock));

    render(<KararOdasi slug={null} baslangicSayfa="projeler" />);

    expect(await screen.findByText('Gece Istasyonu')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Projeyi aç' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Kararı aç' }));

    expect(
      await screen.findByPlaceholderText(
        'Onay notu zorunlu: hikâye onayı sizin sözünüzle kaydedilir.',
      ),
    ).toBeInTheDocument();
  });

  it('Projeler ekranında yeni film oluşturup seçili kipi gönderir', async () => {
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse({ projects: [] }))
      .mockResolvedValueOnce(jsonResponse({ ok: true, slug: 'gece-treni' }))
      .mockResolvedValueOnce(jsonResponse(ornekYanit()))
      .mockResolvedValueOnce(jsonResponse({ projects: [{ slug: 'gece-treni', title: 'Gece Treni' }] }))
      .mockResolvedValueOnce(jsonResponse(ornekYanit()));
    vi.stubGlobal('fetch', sayacSusturucu(fetchMock));

    render(<KararOdasi slug={null} baslangicSayfa="projeler" />);

    fireEvent.click(screen.getByRole('button', { name: 'Yönetmen kipi' }));
    fireEvent.change(screen.getByLabelText('Film başlığı'), { target: { value: 'Gece Treni' } });
    fireEvent.click(screen.getByRole('button', { name: 'Oluştur ve aç' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ slug: 'gece-treni', title: 'Gece Treni' }),
        }),
      );
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/pilot/olay',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ ad: 'kip_sec', veri: { kip: 'yonetmen' } }),
        }),
      );
    });
  });

  it('Pano sekmesi sistem sağlığı, telemetri, işler ve son projeleri gösterir', async () => {
    const fetchMock = vi.fn<typeof fetch>((input) => {
      const url = String(input);
      if (url === '/api/health') {
        return Promise.resolve(
          jsonResponse({ status: 'ok', sinema_version: '2.9.0', doctor_ok: true, ffmpeg_ok: true, ffmpeg: '9.0' }),
        );
      }
      if (url === '/api/system/telemetry') {
        return Promise.resolve(
          jsonResponse({
            ram: { total_gb: 48, used_gb: 16, available_gb: 32, mlx_serve_rss_gb: 1.2, h3_preflight_ok: true },
            mlx_serve: { url: 'http://127.0.0.1:11234', online: true, model_count: 2, models: [] },
            gpu: { busy: false },
          }),
        );
      }
      if (url === '/api/queue') {
        return Promise.resolve(jsonResponse({ items: [{ durum: 'bekliyor' }], pending_minutes: 12 }));
      }
      if (url === '/api/jobs') {
        return Promise.resolve(
          jsonResponse({
            jobs: [{ job_id: 'j1', command_label: 'Pilot: amat', status: 'running', started_at: '2026-12-03T10:00:00' }],
          }),
        );
      }
      if (url === '/api/projects') {
        return Promise.resolve(jsonResponse({ projects: [{ slug: 'amat', title: 'Amat', current_stage: '4 Cekim' }] }));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<KararOdasi slug={null} baslangicSayfa="pano" />);

    expect(await screen.findByText('v2.9.0')).toBeInTheDocument();
    expect(screen.getByText('32.0 / 48 GB')).toBeInTheDocument();
    expect(screen.getByText('Pilot: amat')).toBeInTheDocument();
    expect(screen.getByText('Amat')).toBeInTheDocument();
  });

  it('Kurulum sekmesi doctor, model seçimi, netlik politikası, bulut API ve MLX boşaltmayı çalıştırır', async () => {
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      if (url === '/api/system/telemetry') {
        return Promise.resolve(
          jsonResponse({
            ram: { total_gb: 48, used_gb: 20, available_gb: 28, mlx_serve_rss_gb: 3.5, h3_preflight_ok: true },
            mlx_serve: { url: 'http://127.0.0.1:11234', online: true, model_count: 1, models: [{ id: 'org/qwen', state: 'ready' }] },
            gpu: { busy: false },
          }),
        );
      }
      if (url === '/api/system/doctor') {
        return Promise.resolve(
          jsonResponse({
            ok: true,
            items: [{ seviye: 'ZORUNLU', ad: 'ffmpeg', detay: '9.0', ok: true }],
          }),
        );
      }
      if (url === '/api/models') {
        return Promise.resolve(
          jsonResponse({
            free_gb: 28,
            server_online: true,
            cache_only: [],
            roles: [
              {
                role: 'metin',
                title: 'Metin ve çeviri',
                help: 'Dil modeli',
                current: 'org/qwen',
                options: [
                  { id: 'org/qwen', label: 'qwen', loaded: true },
                  { id: 'org/gemma', label: 'gemma', loaded: false },
                ],
              },
            ],
          }),
        );
      }
      if (url === '/api/settings/models' && init?.method === 'PUT') {
        return Promise.resolve(
          jsonResponse({
            free_gb: 28,
            server_online: true,
            cache_only: [],
            roles: [
              {
                role: 'metin',
                title: 'Metin ve çeviri',
                help: 'Dil modeli',
                current: 'org/gemma',
                options: [
                  { id: 'org/qwen', label: 'qwen', loaded: true },
                  { id: 'org/gemma', label: 'gemma', loaded: false },
                ],
              },
            ],
          }),
        );
      }
      if (url === '/api/system/quality-policy') {
        return Promise.resolve(jsonResponse({ prova_katman: 'kilit', prova_adim: 8, final_katman: 'kilit', final_adim: 8 }));
      }
      if (url === '/api/system/cloud-apis') {
        return Promise.resolve(jsonResponse({ providers: [], store_path: '~/.filmfactory/cloud_apis.json' }));
      }
      if (url === '/api/system/mcp') {
        return Promise.resolve(
          jsonResponse({
            server_exists: true,
            server_path: '/mcp',
            sdk_installed: true,
            api_url: 'http://127.0.0.1:8742',
            clients: [],
            tools: [],
            json_snippet: '{}',
            toml_snippet: '',
          }),
        );
      }
      if (url === '/api/system/mlx/unload' && init?.method === 'POST') {
        return Promise.resolve(jsonResponse({ ok: true, mlx_rss_freed_gb: 2.5 }));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<KararOdasi slug={null} baslangicSayfa="kurulum" />);

    expect(await screen.findByText('ffmpeg')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Belleği boşalt' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith('/api/system/mlx/unload', { method: 'POST' });
    });

    fireEvent.click(screen.getByRole('tab', { name: 'Model Seçimleri' }));
    const select = await screen.findByLabelText('Metin ve çeviri modeli');
    fireEvent.change(select, { target: { value: 'org/gemma' } });
    fireEvent.click(screen.getByRole('button', { name: 'Seçimleri kaydet' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/settings/models',
        expect.objectContaining({
          method: 'PUT',
          body: JSON.stringify({ secimler: { metin: 'org/gemma' } }),
        }),
      );
    });
  });

  it('pilot bosta iken pilot duvarı yerine çalışma alanını açar; üst çubukta kip ve Pilotu başlat çalışır', async () => {
    const otoBosta = ornekYanit({
      pilot: {
        durum: 'bosta',
        adim: null,
        karar: null,
        sor: [],
        gecmis: [],
        uyarilar: [],
        teslim: null,
        son_hata: null,
      },
      omurga: {
        adimlar: [
          {
            id: 'temel',
            ad: 'Temel bilgiler',
            durum: 'bekliyor',
            ekran: 1,
            neden: 'Brief en az 3 satır olmalı.',
          },
        ],
        siradaki: 'temel',
        kip: 'otomatik',
      },
    });
    const yonBosta: PilotYaniti = {
      ...otoBosta,
      omurga: { ...otoBosta.omurga, kip: 'yonetmen' },
    };
    const calisan: PilotYaniti = {
      ...yonBosta,
      pilot: { ...yonBosta.pilot, durum: 'calisiyor', adim: 'temel' },
    };

    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      if (url === '/api/projects/test-001/brief') {
        return Promise.resolve(
          jsonResponse({
            slug: 'test-001',
            brief_md: '# Kısa film brief',
            anlatim: 'Gece treninde iki yolcu.',
            content_line_count: 4,
            territory: ['TR'],
            h3_lisans_kabul: false,
            h3_gerekli: false,
            aspect: '16:9',
            fps: 24,
          }),
        );
      }
      if (url === '/api/projects/test-001/pilot/olay' && init?.method === 'POST') {
        const body = JSON.parse(String(init.body)) as { ad: string };
        if (body.ad === 'kip_sec') return Promise.resolve(jsonResponse(yonBosta));
        if (body.ad === 'basla') return Promise.resolve(jsonResponse(calisan));
      }
      return Promise.resolve(jsonResponse(otoBosta));
    });
    vi.stubGlobal('fetch', sayacSusturucu(fetchMock));

    render(<KararOdasi slug="test-001" />);

    fireEvent.click(await screen.findByRole('button', { name: "Başlangıç'ı aç" }));
    expect(await screen.findByLabelText('Amaç')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Otomatik pilotu başlat' })).not.toBeInTheDocument();
    // Engel üstteki durum satırında (bar-note) ve pasif "sonraki" düğmesinin yanında görünür; aşama başlığı yalnız ekran okuyucuya.
    expect(document.querySelector('.bar-note')).toHaveTextContent(/Brief en az 3 satır olmalı/);
    expect(screen.getByText('Temel bilgiler: Brief en az 3 satır olmalı.')).toHaveClass('ekran-okuyucu');
    expect(screen.getAllByText(/Brief en az 3 satır olmalı/)).toHaveLength(3);

    fireEvent.click(screen.getByRole('button', { name: 'Proje özeti' }));
    fireEvent.click(await screen.findByRole('tab', { name: 'Kararlar' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Yönetmen' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/test-001/pilot/olay',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ ad: 'kip_sec', veri: { kip: 'yonetmen' } }),
        }),
      );
    });

    fireEvent.click(screen.getByRole('button', { name: 'Pilotu başlat' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/test-001/pilot/olay',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ ad: 'basla' }),
        }),
      );
    });
    expect(await screen.findByRole('button', { name: 'Duraklat' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Durdur' })).toBeInTheDocument();
  });

  it('pilot duraklatildi iken çalışma alanını gösterir ve üst çubukta Devam et + Durdur bulunur', async () => {
    const durak = ornekYanit({
      pilot: {
        durum: 'duraklatildi',
        adim: 'sinopsis',
        karar: null,
        sor: [],
        gecmis: [],
        uyarilar: [],
        teslim: null,
        son_hata: null,
      },
    });
    vi.stubGlobal('fetch', vi.fn<typeof fetch>().mockResolvedValue(jsonResponse(durak)));

    render(<KararOdasi slug="test-001" />);

    fireEvent.click(await screen.findByRole('tab', { name: 'Kararlar' }));
    expect(await screen.findByRole('button', { name: 'Devam et' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Durdur' })).toBeInTheDocument();
    ozettenCik();
    expect(await screen.findByRole('heading', { name: 'Hikâye' })).toBeInTheDocument();
  });

  it('karar_bekliyor durumunda üst çubukta Pilotu durdur bulunur ve durdur olayı gönderir', async () => {
    const bekleyen = ornekYanit();
    const bosta = ornekYanit({
      pilot: { ...bekleyen.pilot, durum: 'bosta', karar: null },
    });
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse(bekleyen))
      .mockResolvedValueOnce(jsonResponse(bosta));
    vi.stubGlobal('fetch', sayacSusturucu(fetchMock));

    render(<KararOdasi slug="test-001" />);

    fireEvent.click(await screen.findByRole('tab', { name: 'Kararlar' }));
    const durdurBtn = await screen.findByRole('button', { name: 'Pilotu durdur' });
    fireEvent.click(durdurBtn);

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/test-001/pilot/olay',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ ad: 'durdur' }),
        }),
      );
    });
  });

  it('400/409 hatalarında sunucunun gerçek detail mesajını gösterir', async () => {
    const baslangic = ornekYanit();
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse(baslangic))
      .mockResolvedValueOnce(jsonResponse({ detail: 'Pilot bu film için zaten çalışıyor.' }, 409));
    vi.stubGlobal('fetch', sayacSusturucu(fetchMock));

    render(<KararOdasi slug="test-001" />);

    fireEvent.click(await screen.findByRole('tab', { name: 'Kararlar' }));
    expect(await screen.findByRole('button', { name: 'Yönetmen' })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Yönetmen' }));

    expect(await screen.findByText('Pilot bu film için zaten çalışıyor.')).toBeInTheDocument();
  });

  it('karar_bekliyor/sinopsis yanıtında Sinopsis ekranı açılır ve onay POST olay gönderir', async () => {
    const baslangic = ornekYanit();
    const sonrasi = ornekYanit({
      pilot: {
        ...baslangic.pilot,
        durum: 'calisiyor',
        adim: 'look_oneri',
        karar: null,
      },
    });
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse(baslangic))
      .mockResolvedValueOnce(jsonResponse(sonrasi));
    vi.stubGlobal('fetch', sayacSusturucu(fetchMock));

    render(<KararOdasi slug="test-001" />);

    fireEvent.click(await screen.findByRole('button', { name: 'Kararı aç' }));
    const notAlani = await screen.findByPlaceholderText(
      'Onay notu zorunlu: hikâye onayı sizin sözünüzle kaydedilir.',
    );
    fireEvent.change(notAlani, { target: { value: 'Uygun' } });
    fireEvent.click(
      screen.getByRole('button', {
        name: 'Sinopsisi onayla ve mastera kadar ilerle',
      }),
    );

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/test-001/pilot/olay',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({
            ad: 'karar_ver',
            veri: { karar: 'sinopsis', not: 'Uygun' },
          }),
        }),
      );
    });
  });

  it('bitmiş Hikâye butonuna tıklayınca önce duraklat, sonra önce okuma, sonra düzenleme ve açık geri sarma onayı verir', async () => {
    const aktif = ornekYanit({
      pilot: {
        durum: 'calisiyor',
        adim: 'plan_taslagi',
        karar: null,
        sor: [],
        gecmis: [
          { adim: 'sinopsis', ad: 'Sinopsis', soz: 'Uygun', kaynak: 'yonetmen' },
        ],
        uyarilar: [],
        teslim: null,
        son_hata: null,
      },
      omurga: {
        adimlar: [
          { id: 'temel', ad: 'Temel bilgiler', durum: 'gecti', ekran: 1 },
          { id: 'anlatim', ad: 'Brief', durum: 'gecti', ekran: 2 },
          { id: 'sinopsis', ad: 'Sinopsis', durum: 'onayli', ekran: 2 },
          { id: 'look_oneri', ad: 'Look önerisi', durum: 'gecti', ekran: 3 },
          { id: 'plan_taslagi', ad: 'Plan taslağı', durum: 'calisiyor', ekran: 5 },
        ],
        siradaki: 'plan_taslagi',
        kip: 'otomatik',
      },
    });
    const duraklatilmis = {
      ...aktif,
      pilot: { ...aktif.pilot, durum: 'duraklatildi' as const },
    };
    const geriSarilmis = ornekYanit();

    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      if (url.endsWith('/story')) return Promise.resolve(jsonResponse({
        anlatim: { var: true }, sinopsis: { durum: 'onayli' }, senaryo: { durum: 'taslak' },
        sinopsis_metin: 'Kaydedilmiş sinopsis', sahneler: [],
      }));
      if (url.endsWith('/brief')) return Promise.resolve(jsonResponse({ anlatim: 'Kaydedilmiş anlatım' }));
      if (url.endsWith('/olay')) {
        return Promise.resolve(jsonResponse(String(init?.body).includes('geri_sar') ? geriSarilmis : duraklatilmis));
      }
      return Promise.resolve(jsonResponse(aktif));
    });
    vi.stubGlobal('fetch', sayacSusturucu(fetchMock));

    render(<KararOdasi slug="test-001" />);

    const hikayeBtn = await screen.findByRole('button', { name: 'Hikâye' });
    fireEvent.click(hikayeBtn);

    await waitFor(() => {
      expect(fetchMock).toHaveBeenNthCalledWith(
        2,
        '/api/projects/test-001/pilot/olay',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ ad: 'duraklat' }),
        }),
      );
    });

    const degistirBtn = await screen.findByRole('button', { name: 'Değiştir' });
    expect(await screen.findByLabelText('Yönetmenin hikâye anlatımı')).toHaveValue('Kaydedilmiş anlatım');
    expect(screen.getByLabelText('Yönetmenin hikâye anlatımı')).toBeDisabled();
    fireEvent.click(degistirBtn);
    expect(screen.getByLabelText('Yönetmenin hikâye anlatımı')).toBeEnabled();
    expect(fetchMock.mock.calls.filter(([url]) => String(url).endsWith('/olay'))).toHaveLength(1);
    fireEvent.click(screen.getByRole('button', { name: 'Bu aşamadan yeniden ilerle' }));
    fireEvent.click(screen.getByRole('button', { name: 'Onayla ve yeniden ilerle' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/test-001/pilot/olay',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ ad: 'geri_sar', veri: { adim: 'anlatim' } }),
        }),
      );
    });
  });

  it('pilot karar beklerken sırası gelmemiş Storyboard kilitli değildir; tıklanınca pilot duraklatılır', async () => {
    const aktif = ornekYanit();
    const duraklatilmis = { ...aktif, pilot: { ...aktif.pilot, durum: 'duraklatildi' as const } };
    const fetchMock = vi.fn<typeof fetch>((input) =>
      Promise.resolve(jsonResponse(String(input).endsWith('/olay') ? duraklatilmis : aktif)));
    vi.stubGlobal('fetch', sayacSusturucu(fetchMock));

    render(<KararOdasi slug="test-001" />);

    const storyboardBtn = await screen.findByRole('button', { name: 'Storyboard' });
    expect(storyboardBtn).toBeEnabled();
    fireEvent.click(storyboardBtn);

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/test-001/pilot/olay',
        expect.objectContaining({ method: 'POST', body: JSON.stringify({ ad: 'duraklat' }) }),
      );
    });
  });

  it('üst şeritte Look ve Kimlikler ayrı ekran değildir; Hikâye içinde sekmedir', async () => {
    vi.stubGlobal('fetch', vi.fn<typeof fetch>((input) => {
      const url = String(input);
      if (url.endsWith('/story')) return Promise.resolve(jsonResponse({
        anlatim: { var: true }, sinopsis: { durum: 'taslak' }, senaryo: { durum: 'yok', sahne: 0, detayli: 0 },
        sinopsis_metin: '', sahneler: [],
      }));
      if (url.endsWith('/brief')) return Promise.resolve(jsonResponse({ anlatim: 'Anlatım' }));
      return Promise.resolve(jsonResponse(ornekYanit()));
    }));
    render(<KararOdasi slug="test-001" />);
    const serit = await screen.findByRole('navigation', { name: 'Ekranlar' });
    await waitFor(() => expect(within(serit).getByRole('button', { name: /Hikâye/ })).toBeInTheDocument());
    expect(within(serit).queryByRole('button', { name: /^Look/ })).toBeNull();
    expect(within(serit).queryByRole('button', { name: /^Kimlikler/ })).toBeNull();
    expect(within(serit).getByRole('button', { name: /Storyboard/ })).toBeInTheDocument();
  });

  it('hata yanıtında nedeni gösteren hata ekranını açar', async () => {
    const hatali = ornekYanit({
      pilot: {
        durum: 'hata',
        adim: 'cekim',
        karar: null,
        sor: [],
        gecmis: [],
        uyarilar: [],
        teslim: null,
        son_hata: "Brief'teki 4 saatlik GPU bütçesi yetmiyor",
      },
      omurga: {
        adimlar: [
          { id: 'cekim', ad: 'Çekim', durum: 'kaldi', ekran: 7 },
        ],
        siradaki: 'cekim',
        kip: 'otomatik',
      },
    });
    vi.stubGlobal('fetch', vi.fn<typeof fetch>().mockResolvedValue(jsonResponse(hatali)));

    render(<KararOdasi slug="test-001" />);

    fireEvent.click(await screen.findByRole('button', { name: 'Hatayı aç' }));
    expect(
      await screen.findByRole('button', { name: 'Yeniden dene' }),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Brief'teki 4 saatlik GPU bütçesi yetmiyor"),
    ).toBeInTheDocument();
  });

  it('backend 500 yanıtında "Pilot durumu okunamadı" ve "Yeniden dene" gösterir', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn<typeof fetch>()
        .mockResolvedValue(new Response('Hata', { status: 500 })),
    );

    render(<KararOdasi slug="test-001" />);

    expect(
      await screen.findByText('Pilot durumu okunamadı'),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: 'Yeniden dene' }),
    ).toBeInTheDocument();
  });
});

describe('KararOdasi: Proje özeti açılışı', () => {
  function briefEksikYanit(): PilotYaniti {
    return ornekYanit({
      pilot: {
        durum: 'bosta', adim: null, karar: null, sor: [], gecmis: [], uyarilar: [], teslim: null, son_hata: null,
      },
      omurga: {
        adimlar: [{ id: 'temel', ad: 'Temel bilgiler', durum: 'bekliyor', ekran: 1, neden: 'Brief en az 3 satır olmalı.' }],
        siradaki: 'temel',
        kip: 'otomatik',
      },
    });
  }

  function briefApi(yanit: PilotYaniti) {
    return vi.fn<typeof fetch>((input) => {
      const url = String(input);
      if (url.endsWith('/brief')) {
        return Promise.resolve(jsonResponse({
          slug: 'test-001', brief_md: '', anlatim: '', content_line_count: 0, territory: ['TR'],
          h3_lisans_kabul: false, h3_gerekli: false, aspect: '16:9', fps: 24,
        }));
      }
      if (url.endsWith('/story')) {
        return Promise.resolve(jsonResponse({
          anlatim: { var: true }, sinopsis: { durum: 'taslak' }, senaryo: { durum: 'yok', sahne: 0, detayli: 0 },
          sinopsis_metin: '', sahneler: [],
        }));
      }
      if (url === '/api/queue') return Promise.resolve(jsonResponse({ items: [], pending_minutes: 0 }));
      if (url === '/api/jobs') return Promise.resolve(jsonResponse({ jobs: [] }));
      return Promise.resolve(jsonResponse(yanit));
    });
  }

  it('film açılınca ilk ekran Proje özeti olur ve üç grup görünür', async () => {
    vi.stubGlobal('fetch', briefApi(ornekYanit()));
    render(<KararOdasi slug="test-001" />);
    expect(await screen.findByText('Hazırlık')).toBeInTheDocument();
    expect(screen.getByText('Prodüksiyon')).toBeInTheDocument();
    expect(screen.getByText('Post ve teslim')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Proje özeti' })).toHaveAttribute('aria-current', 'page');
  });

  it("Başlangıç'ı aç ile Başlangıç ekranı açılır ve özet kapanır", async () => {
    vi.stubGlobal('fetch', briefApi(briefEksikYanit()));
    render(<KararOdasi slug="test-001" />);
    fireEvent.click(await screen.findByRole('button', { name: "Başlangıç'ı aç" }));
    expect(await screen.findByLabelText('Amaç')).toBeInTheDocument();
    expect(screen.queryByText('Post ve teslim')).toBeNull();
    expect(screen.getByRole('button', { name: 'Proje özeti' })).not.toHaveAttribute('aria-current');
  });

  it("kirli çalışmada Proje özeti'ne geçişte onay sorulur", async () => {
    vi.stubGlobal('fetch', briefApi(briefEksikYanit()));
    const onay = vi.spyOn(window, 'confirm').mockReturnValue(false);
    render(<KararOdasi slug="test-001" />);
    fireEvent.click(await screen.findByRole('button', { name: "Başlangıç'ı aç" }));
    const amac = await screen.findByLabelText('Amaç');
    fireEvent.change(amac, { target: { value: 'Yeni amaç metni' } });

    fireEvent.click(screen.getByRole('button', { name: 'Proje özeti' }));
    expect(onay).toHaveBeenCalledTimes(1);
    expect(screen.getByLabelText('Amaç')).toBeInTheDocument();

    onay.mockReturnValue(true);
    fireEvent.click(screen.getByRole('button', { name: 'Proje özeti' }));
    expect(await screen.findByText('Post ve teslim')).toBeInTheDocument();
  });

  it("karar beklerken özetteki 'Kararı aç' özeti kapatıp kararı gösterir", async () => {
    vi.stubGlobal('fetch', briefApi(ornekYanit()));
    render(<KararOdasi slug="test-001" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Kararı aç' }));
    const sag = await screen.findByRole('region', { name: 'Ayrıntı paneli' });
    expect(
      within(sag).getByPlaceholderText('Onay notu zorunlu: hikâye onayı sizin sözünüzle kaydedilir.'),
    ).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Çalışma alanı' })).toBeInTheDocument();
  });
});

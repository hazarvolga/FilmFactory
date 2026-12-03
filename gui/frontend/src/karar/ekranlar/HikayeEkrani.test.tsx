import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { HikayeEkrani } from './HikayeEkrani';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function bazStory(overrides: Record<string, unknown> = {}) {
  return {
    anlatim: { var: true, karakter: 42 },
    sinopsis: {
      durum: 'taslak',
      model: 'qwen',
      zaman: '2026-01-01',
      onay: null,
      karakter: 120,
    },
    senaryo: {
      durum: 'taslak',
      sahne: 2,
      detayli: 2,
      model: 'qwen',
      zaman: '2026-01-01',
      onay: null,
      kaynak: 'model',
    },
    sinopsis_metin: 'Gece treni sisli vadiden geçer.',
    sahneler: [
      {
        id: 's01',
        no: 1,
        baslik: 'İstasyon açılışı',
        perde: 1,
        mekan: 'istasyon',
        saat: 'gece',
        karakterler: ['kaptan'],
        nesneler: ['fener'],
        olay: 'Kaptan peronda bekler.',
        sure_sn: 12,
        detay: true,
      },
      {
        id: 's02',
        no: 2,
        baslik: 'Vagon içi',
        perde: 2,
        mekan: 'vagon',
        saat: 'gece',
        karakterler: ['kaptan'],
        olay: 'Fener söner ve tren hızlanır.',
        sure_sn: 18,
        detay: true,
      },
    ],
    yeni_oneriler: [],
    ...overrides,
  };
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe('HikayeEkrani', () => {
  it('Anlatım metnini yükler ve PUT /brief/anlatim ile kaydeder', async () => {
    const onDegisti = vi.fn();
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      if (url === '/api/projects/gece-treni/story') {
        return Promise.resolve(jsonResponse(bazStory()));
      }
      if (url === '/api/projects/gece-treni/brief') {
        return Promise.resolve(
          jsonResponse({
            slug: 'gece-treni',
            brief_md: '# Brief',
            anlatim: 'İlk anlatım metni',
            content_line_count: 1,
            territory: ['TR'],
            h3_lisans_kabul: false,
            h3_gerekli: false,
            aspect: '16:9',
            fps: 24,
          }),
        );
      }
      if (url === '/api/projects/gece-treni/brief/anlatim' && init?.method === 'PUT') {
        return Promise.resolve(jsonResponse({ ok: true }));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<HikayeEkrani slug="gece-treni" onDegisti={onDegisti} />);

    const alan = await screen.findByLabelText('Yönetmenin hikâye anlatımı');
    expect(alan).toHaveValue('İlk anlatım metni');

    fireEvent.change(alan, { target: { value: 'Güncel hikâye anlatımı' } });
    fireEvent.click(screen.getByRole('button', { name: 'Anlatımı kaydet' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/brief/anlatim',
        expect.objectContaining({
          method: 'PUT',
          body: JSON.stringify({ metin: 'Güncel hikâye anlatımı' }),
        }),
      );
    });
    expect(await screen.findByText('Anlatım kaydedildi.')).toBeInTheDocument();
    expect(onDegisti).toHaveBeenCalledTimes(1);
  });

  it('Sinopsis sekmesinde düzenleme kaydeder ve yönetmen notuyla onaylar', async () => {
    const onDegisti = vi.fn();
    const guncel = bazStory({ sinopsis_metin: 'Yeni sinopsis metni.' });
    const onayli = bazStory({
      sinopsis_metin: 'Yeni sinopsis metni.',
      sinopsis: {
        durum: 'onayli',
        model: 'qwen',
        zaman: '2026-01-02',
        onay: { not: 'Akış uygun', zaman: '2026-01-02', kaynak: 'yonetmen' },
        karakter: 20,
      },
    });
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      if (url === '/api/projects/gece-treni/story') {
        return Promise.resolve(jsonResponse(bazStory()));
      }
      if (url === '/api/projects/gece-treni/brief') {
        return Promise.resolve(jsonResponse({ anlatim: 'Anlatım' }));
      }
      if (url === '/api/projects/gece-treni/story/sinopsis' && init?.method === 'PUT') {
        return Promise.resolve(jsonResponse(guncel));
      }
      if (url === '/api/projects/gece-treni/story/sinopsis/approve' && init?.method === 'POST') {
        return Promise.resolve(jsonResponse(onayli));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<HikayeEkrani slug="gece-treni" onDegisti={onDegisti} />);
    await screen.findByLabelText('Yönetmenin hikâye anlatımı');

    fireEvent.click(screen.getByRole('tab', { name: 'Sinopsis' }));
    const sinopsisAlan = screen.getByLabelText('Sinopsis metni');
    expect(sinopsisAlan).toHaveValue('Gece treni sisli vadiden geçer.');

    fireEvent.change(sinopsisAlan, { target: { value: 'Yeni sinopsis metni.' } });
    fireEvent.click(screen.getByRole('button', { name: 'Sinopsisi kaydet' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/story/sinopsis',
        expect.objectContaining({
          method: 'PUT',
          body: JSON.stringify({ metin: 'Yeni sinopsis metni.' }),
        }),
      );
    });

    const onayGiris = await screen.findByLabelText('Notunuz (isteğe bağlı)');
    fireEvent.change(onayGiris, { target: { value: 'Akış uygun' } });
    fireEvent.click(screen.getByRole('button', { name: 'Sinopsisi onayla' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/story/sinopsis/approve',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ not_: 'Akış uygun' }),
        }),
      );
    });
    expect(await screen.findByText('Sinopsis onaylandı.')).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Sahneler ve Senaryo (2)' })).toHaveAttribute('aria-selected', 'true');
    fireEvent.click(screen.getByRole('tab', { name: 'Sinopsis' }));
    expect(screen.getByText('Onay notu: Akış uygun')).toBeInTheDocument();
  });

  it('Senaryo ve Sekanslar sekmelerinde sahneleri düzenler, kaydeder ve perdelere göre gruplar', async () => {
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      if (url === '/api/projects/gece-treni/story') {
        return Promise.resolve(jsonResponse(bazStory()));
      }
      if (url === '/api/projects/gece-treni/brief') {
        return Promise.resolve(jsonResponse({ anlatim: 'Anlatım' }));
      }
      if (url === '/api/projects/gece-treni/story/senaryo' && init?.method === 'PUT') {
        const parsed = JSON.parse(String(init.body)) as { sahneler: unknown[] };
        return Promise.resolve(jsonResponse(bazStory({ sahneler: parsed.sahneler })));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<HikayeEkrani slug="gece-treni" />);
    await screen.findByLabelText('Yönetmenin hikâye anlatımı');

    fireEvent.click(screen.getByRole('tab', { name: 'Sahneler ve Senaryo (2)' }));
    const baslikInput = screen.getByLabelText('Sahne 1 başlığı');
    fireEvent.change(baslikInput, { target: { value: 'Sisli istasyon' } });
    fireEvent.click(screen.getByRole('button', { name: 'Senaryoyu kaydet' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/story/senaryo',
        expect.objectContaining({ method: 'PUT' }),
      );
    });

    fireEvent.click(screen.getByRole('tab', { name: 'Sekanslar (2)' }));
    expect(screen.getByRole('region', { name: 'Sekans 1' })).toHaveTextContent('Perde 1');
    expect(screen.getByRole('region', { name: 'Sekans 2' })).toHaveTextContent('Perde 2');
    expect(screen.getByText('#1 · Sisli istasyon')).toBeInTheDocument();
    expect(screen.getByText('#2 · Vagon içi')).toBeInTheDocument();
  });
  it('doğrudan girdi için önce önizleme yapar, ayrı eylemle aktarır ve sinopsis istemez', async () => {
    const dogrudan = bazStory({
      anlatim_tur: { tur: 'plan_listesi', otomatik: true, kanit: { pik_satir: 2, kimlikli: 2 } },
      sinopsis: { durum: 'atlandi (plan_listesi)' },
      sahneler: [],
    });
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      if (url.endsWith('/brief')) return Promise.resolve(jsonResponse({ anlatim: 'Plan listesi' }));
      if (url.endsWith('/story')) return Promise.resolve(jsonResponse(dogrudan));
      if (url.endsWith('/plan-ice-aktar')) return Promise.resolve(jsonResponse({
        yazildi: JSON.parse(String(init?.body)).yaz, planlar: ['sc01_sh01', 'sc02_sh01'], sahneler: 2, atlanan: [],
      }));
      throw new Error(`Beklenmeyen istek: ${url}`);
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<HikayeEkrani slug="gece-treni" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Sahneler ve Senaryo’ya geç' }));
    fireEvent.click(screen.getByRole('button', { name: 'Plan ve sahneleri önizle' }));
    expect(await screen.findByText('Önizleme · 2 plan, 2 sahne')).toBeInTheDocument();
    const aktarim = () => fetchMock.mock.calls
      .filter(([url]) => String(url).endsWith('/plan-ice-aktar'))
      .map(([, init]) => JSON.parse(String(init?.body)));
    expect(aktarim()).toEqual([{ yaz: false }]);
    fireEvent.click(screen.getByRole('button', { name: 'Plan ve sahneleri aktar' }));
    expect(await screen.findByText(/2 plan ve 2 sahne aktarıldı/)).toBeInTheDocument();
    expect(aktarim()).toEqual([{ yaz: false }, { yaz: true }]);
  });

  it('Sinopsisi onayla not boşken etkindir ve tıklanınca boş notla istek gönderir', async () => {
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      if (url === '/api/projects/gece-treni/story') return Promise.resolve(jsonResponse(bazStory()));
      if (url === '/api/projects/gece-treni/brief') return Promise.resolve(jsonResponse({ anlatim: 'Anlatım' }));
      if (url === '/api/projects/gece-treni/story/sinopsis/approve' && init?.method === 'POST') {
        return Promise.resolve(jsonResponse(bazStory()));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<HikayeEkrani slug="gece-treni" />);
    await screen.findByLabelText('Yönetmenin hikâye anlatımı');
    fireEvent.click(screen.getByRole('tab', { name: 'Sinopsis' }));
    const onayla = await screen.findByRole('button', { name: 'Sinopsisi onayla' });
    expect(onayla).toBeEnabled();
    fireEvent.click(onayla);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/story/sinopsis/approve',
        expect.objectContaining({ method: 'POST', body: JSON.stringify({ not_: '' }) }),
      );
    });
  });
});

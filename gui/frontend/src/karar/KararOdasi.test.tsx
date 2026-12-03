import { fireEvent, render, screen, waitFor } from '@testing-library/react';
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

afterEach(() => {
  vi.restoreAllMocks();
});

describe('KararOdasi', () => {
  it('slug null iken "Proje seçilmedi" ve ana sayfa bağlantısı gösterir', () => {
    render(<KararOdasi slug={null} />);

    expect(screen.getByText(/Proje seçilmedi/i)).toBeInTheDocument();
    const baglanti = screen.getByRole('link');
    expect(baglanti).toHaveAttribute('href', '/');
  });

  it('slug null iken mevcut projeleri listeler ve Aç tıklanınca karar odasını açar', async () => {
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(
        jsonResponse({
          projects: [{ slug: 'deneme-sinopsis', title: 'Gece Istasyonu' }],
        }),
      )
      .mockResolvedValueOnce(jsonResponse(ornekYanit()));
    vi.stubGlobal('fetch', fetchMock);

    render(<KararOdasi slug={null} />);

    expect(await screen.findByText('Gece Istasyonu')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Aç' }));

    expect(
      await screen.findByPlaceholderText(
        'Onay notu zorunlu: hikâye onayı sizin sözünüzle kaydedilir.',
      ),
    ).toBeInTheDocument();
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
    vi.stubGlobal('fetch', fetchMock);

    render(<KararOdasi slug="test-001" />);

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

  it('bitmiş Hikâye butonuna tıklayınca önce duraklat, sonra Hikâye görünümü ve Değiştir -> geri_sar', async () => {
    const aktif = ornekYanit({
      pilot: {
        durum: 'calisiyor',
        adim: 'look_oneri',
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
          { id: 'look_oneri', ad: 'Look önerisi', durum: 'calisiyor', ekran: 3 },
        ],
        siradaki: 'look_oneri',
        kip: 'otomatik',
      },
    });
    const duraklatilmis = {
      ...aktif,
      pilot: { ...aktif.pilot, durum: 'duraklatildi' as const },
    };
    const geriSarilmis = ornekYanit();

    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse(aktif))
      .mockResolvedValueOnce(jsonResponse(duraklatilmis))
      .mockResolvedValueOnce(jsonResponse(geriSarilmis));
    vi.stubGlobal('fetch', fetchMock);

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
    fireEvent.click(degistirBtn);

    await waitFor(() => {
      expect(fetchMock).toHaveBeenNthCalledWith(
        3,
        '/api/projects/test-001/pilot/olay',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ ad: 'geri_sar', veri: { adim: 'anlatim' } }),
        }),
      );
    });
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
        son_hata: 'Brief\'teki 4 saatlik GPU bütçesi yetmiyor',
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

    expect(
      await screen.findByText("Brief'teki 4 saatlik GPU bütçesi yetmiyor"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: 'Yeniden dene' }),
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

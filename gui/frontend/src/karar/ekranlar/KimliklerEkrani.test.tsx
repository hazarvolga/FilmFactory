import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { KimliklerEkrani } from './KimliklerEkrani';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function bazContinuity() {
  return {
    continuity: {
      characters: {
        kaptan: {
          tr: 'Kaptan: yaşlı makinist, yün palto',
          description: 'elderly train captain, wool coat',
          ref: null,
        },
      },
      locations: {
        istasyon: {
          tr: 'İstasyon: sisli taş peron',
          description: 'foggy stone platform',
          ref: '01_bible/referans/mekan/istasyon__plaka.png',
        },
      },
      objects: {},
      time_of_day: {},
    },
  };
}

function bazCast() {
  return {
    adaylar: {
      characters: {
        kaptan: [
          {
            rel_path: '01_bible/referans/karakter/kaptan__aday1.png',
            name: 'kaptan__aday1.png',
            kind: 'aday',
            revize: false,
          },
        ],
      },
      locations: {},
      objects: {},
      time_of_day: {},
    },
    characters: [{ id: 'kaptan', tur: 'insan', tur_acik: true }],
    locations: [{ id: 'istasyon' }],
    objects: [],
  };
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe('KimliklerEkrani', () => {
  it('Continuity ve cast verilerini yükler, yeni öğe ekler ve PUT /continuity çağırır', async () => {
    const onDegisti = vi.fn();
    let guncelCont = bazContinuity().continuity;
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      if (url === '/api/projects/gece-treni/continuity' && (!init || !init.method)) {
        return Promise.resolve(jsonResponse({ continuity: guncelCont }));
      }
      if (url === '/api/projects/gece-treni/continuity' && init?.method === 'PUT') {
        const body = JSON.parse(String(init.body)) as { continuity: typeof guncelCont };
        guncelCont = body.continuity;
        return Promise.resolve(jsonResponse({ ok: true, continuity: guncelCont }));
      }
      if (url === '/api/projects/gece-treni/cast') {
        return Promise.resolve(jsonResponse(bazCast()));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<KimliklerEkrani slug="gece-treni" onDegisti={onDegisti} />);

    expect(await screen.findByText('Kaptan')).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Karakterler (1)' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Mekânlar (1)' })).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Ad'), { target: { value: 'Yolcu Ayşe' } });
    fireEvent.change(
      screen.getByPlaceholderText('Görsel özellikler, kıyafet, malzeme veya atmosfer'),
      { target: { value: 'Yolcu Ayşe: bordo şal, valiz' } },
    );
    fireEvent.click(screen.getByRole('button', { name: 'Yeni karakter ekle' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/continuity',
        expect.objectContaining({ method: 'PUT' }),
      );
    });
    expect(await screen.findByText('yolcu_ayse eklendi.')).toBeInTheDocument();
    expect(onDegisti).toHaveBeenCalledTimes(1);
  });

  it('Önizleme üretme, aday kilitleme ve kilit açma uçlarını çağırır', async () => {
    const onDegisti = vi.fn();
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = String(input);
      if (url === '/api/projects/gece-treni/continuity') {
        return Promise.resolve(jsonResponse(bazContinuity()));
      }
      if (url === '/api/projects/gece-treni/cast') {
        return Promise.resolve(jsonResponse(bazCast()));
      }
      if (
        url === '/api/projects/gece-treni/cast/characters/kaptan/preview' &&
        init?.method === 'POST'
      ) {
        return Promise.resolve(
          jsonResponse({ en: 'elderly train captain, wool coat', candidates: [] }),
        );
      }
      if (
        url === '/api/projects/gece-treni/cast/characters/kaptan/lock' &&
        init?.method === 'POST'
      ) {
        return Promise.resolve(
          jsonResponse({ ref: '01_bible/referans/karakter/kaptan__aday1.png', uyari: '' }),
        );
      }
      if (
        url === '/api/projects/gece-treni/cast/locations/istasyon/unlock' &&
        init?.method === 'POST'
      ) {
        return Promise.resolve(jsonResponse({ ref: null }));
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<KimliklerEkrani slug="gece-treni" onDegisti={onDegisti} />);
    await screen.findByText('Kaptan');

    // Aday görseli mediaUrl ile render edilir
    const adayImg = screen.getByAltText('kaptan adayı kaptan__aday1.png');
    expect(adayImg).toHaveAttribute(
      'src',
      '/api/media/gece-treni/01_bible/referans/karakter/kaptan__aday1.png',
    );

    fireEvent.click(screen.getByRole('button', { name: 'Önizleme üret' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/cast/characters/kaptan/preview',
        expect.objectContaining({ method: 'POST' }),
      );
    });

    fireEvent.click(screen.getByRole('button', { name: 'Kilitle' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/cast/characters/kaptan/lock',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ dosya: '01_bible/referans/karakter/kaptan__aday1.png' }),
        }),
      );
    });

    // Mekânlar sekmesinde kilitli referans ve Kilidi aç butonu
    fireEvent.click(screen.getByRole('tab', { name: 'Mekânlar (1)' }));
    expect(screen.getByAltText('istasyon kilitli referans')).toHaveAttribute(
      'src',
      '/api/media/gece-treni/01_bible/referans/mekan/istasyon__plaka.png',
    );

    fireEvent.click(screen.getByRole('button', { name: 'Kilidi aç' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/gece-treni/cast/locations/istasyon/unlock',
        expect.objectContaining({ method: 'POST' }),
      );
    });
  });
});

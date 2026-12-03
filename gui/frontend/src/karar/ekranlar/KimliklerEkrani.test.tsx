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
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function kur() {
  let guncelCont: Record<string, unknown> = bazContinuity().continuity;
  const fetchMock = vi.fn<typeof fetch>((input, init) => {
    const url = String(input);
    const m = init?.method ?? 'GET';
    if (url === '/api/projects/gece-treni/continuity' && m === 'GET') return Promise.resolve(jsonResponse({ continuity: guncelCont }));
    if (url === '/api/projects/gece-treni/continuity' && m === 'PUT') {
      guncelCont = (JSON.parse(String(init?.body)) as { continuity: Record<string, unknown> }).continuity;
      return Promise.resolve(jsonResponse({ ok: true, continuity: guncelCont }));
    }
    if (url === '/api/projects/gece-treni/cast') return Promise.resolve(jsonResponse(bazCast()));
    if (url.endsWith('/cast/translate')) return Promise.resolve(jsonResponse({ text: 'brass lantern' }));
    if (url.endsWith('/lock')) return Promise.resolve(jsonResponse({ ref: 'x', uyari: '' }));
    if (url.endsWith('/unlock')) return Promise.resolve(jsonResponse({ ref: null }));
    if (url.endsWith('/keyframes')) return Promise.resolve(jsonResponse({ linked: [], others: [] }));
    return Promise.resolve(jsonResponse({}));
  });
  vi.stubGlobal('fetch', fetchMock);
  const cagri = (son: string, method = 'POST') =>
    fetchMock.mock.calls.filter(([u, i]) => String(u).endsWith(son) && (i?.method ?? 'GET') === method);
  return { fetchMock, cagri, sonCont: () => guncelCont };
}

describe('KimliklerEkrani (eski Studio galerisi + Karar Odası kaydı)', () => {
  it('eski galeri kartı ve öneri paneli gelir; yeni öğe taslağa eklenir, "Kimlikleri kaydet" ile PUT /continuity yazar', async () => {
    const onDegisti = vi.fn();
    const { cagri, sonCont } = kur();
    render(<KimliklerEkrani slug="gece-treni" onDegisti={onDegisti} grup="characters" />);
    expect(await screen.findByLabelText('kaptan Türkçe tarifi')).toHaveValue('Kaptan: yaşlı makinist, yün palto');
    expect(screen.getByLabelText('kaptan İngilizce tarifi')).toHaveValue('elderly train captain, wool coat');
    fireEvent.click(screen.getByRole('button', { name: '+ Karakter ekle' }));
    fireEvent.change(screen.getByLabelText('Ad'), { target: { value: 'Kondüktör' } });
    fireEvent.click(screen.getByRole('button', { name: 'Ekle' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Kimlikleri kaydet' }));
    await waitFor(() => expect(cagri('/continuity', 'PUT')).toHaveLength(1));
    expect(Object.keys((sonCont().characters ?? {}) as object)).toContain('konduktor');
    expect(onDegisti).toHaveBeenCalled();
  });

  it('Mekânlar grubunda 3B Set, Kat Planı ve Poly Haven paneli gelir (4.11); diğer gruplarda gelmez', async () => {
    kur();
    const { unmount } = render(<KimliklerEkrani slug="gece-treni" grup="locations" />);
    expect(await screen.findByText('3B Set, Kat Planı ve Poly Haven')).toBeInTheDocument();
    unmount();
    render(<KimliklerEkrani slug="gece-treni" grup="characters" />);
    await screen.findByLabelText('kaptan Türkçe tarifi');
    expect(screen.queryByText('3B Set, Kat Planı ve Poly Haven')).toBeNull();
  });

  it('İngilizce tarif düzenlenebilir (Karar Odası) ve değişiklik kaydedilmemiş sayılır', async () => {
    kur();
    render(<KimliklerEkrani slug="gece-treni" grup="characters" />);
    fireEvent.change(await screen.findByLabelText('kaptan İngilizce tarifi'), { target: { value: 'old captain' } });
    expect(await screen.findByRole('button', { name: 'Kimlikleri kaydet' })).toBeEnabled();
  });

  it('aday çekmecesinden kilitler ve kilitli referansın kilidini açar', async () => {
    const { cagri } = kur();
    const { unmount } = render(<KimliklerEkrani slug="gece-treni" grup="characters" />);
    fireEvent.click(await screen.findByRole('button', { name: 'kaptan ayrıntılarını ve adaylarını aç' }));
    fireEvent.click(await screen.findByRole('option', { name: /kaptan__aday1\.png/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Kilitle: bu referans olsun' }));
    await waitFor(() => expect(cagri('/cast/characters/kaptan/lock')).toHaveLength(1));
    unmount();
    render(<KimliklerEkrani slug="gece-treni" grup="locations" />);
    fireEvent.click(await screen.findByRole('button', { name: 'istasyon ayrıntılarını ve adaylarını aç' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Kilidi aç' }));
    await waitFor(() => expect(cagri('/cast/locations/istasyon/unlock')).toHaveLength(1));
  });

  it('ham continuity.json düzenleyicisi geçerli JSON\'u taslağa uygular, geçersizde hata verir', async () => {
    kur();
    render(<KimliklerEkrani slug="gece-treni" grup="characters" />);
    await screen.findByLabelText('kaptan Türkçe tarifi');
    const det = screen.getByText('Ham continuity.json (gelişmiş)').closest('details')!;
    det.open = true;
    fireEvent(det, new Event('toggle'));
    const alan = await screen.findByLabelText('Ham continuity.json');
    fireEvent.change(alan, { target: { value: '{bozuk' } });
    fireEvent.click(screen.getByRole('button', { name: 'Taslağa uygula' }));
    expect(await screen.findByText(/JSON okunamadı/)).toBeInTheDocument();
    fireEvent.change(alan, { target: { value: '{"characters":{"kaptan":{"tr":"Yeni kaptan"}}}' } });
    fireEvent.click(screen.getByRole('button', { name: 'Taslağa uygula' }));
    expect(await screen.findByRole('button', { name: 'Kimlikleri kaydet' })).toBeEnabled();
  });
});

import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { HikayeEkrani } from './HikayeEkrani';

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

const BASE = '/api/projects/gece';

function sahte() {
  const st = {
    brief: '# Brief\n- **Amaç:** Gece filmi\n- **Ton / duygu:**\n- **Yasaklar:**',
    briefPut: null as null | { brief_md: string; territory: string[]; h3_lisans_kabul: boolean },
    sinopsis: 'yok' as string,
    sahneler: [] as Record<string, unknown>[],
    detayli: 0,
    continuity: {} as Record<string, unknown>,
    look: { var: false, kilitli: false, dna: {}, sablon: {}, uyarilar: [] as string[] },
  };
  const story = () => ({
    anlatim: { var: true, karakter: 30 },
    sinopsis: { durum: st.sinopsis, model: 'q', zaman: '', onay: null, karakter: 40 },
    senaryo: { durum: st.sahneler.length ? 'taslak' : 'yok', sahne: st.sahneler.length, detayli: st.detayli, model: 'q', zaman: '', onay: null },
    sinopsis_metin: st.sinopsis === 'yok' ? '' : 'Gece treni sisli vadiden geçer.',
    sahneler: st.sahneler,
    yeni_oneriler: [],
  });
  const fetchMock = vi.fn<typeof fetch>((input, init) => {
    const url = String(input);
    const m = init?.method ?? 'GET';
    if (url === `${BASE}/brief` && m === 'GET') {
      return Promise.resolve(jsonResponse({
        slug: 'gece', brief_md: st.brief, anlatim: 'Gece treni sisli vadiden geçer.', territory: ['TR'],
        h3_lisans_kabul: true, h3_gerekli: true, aspect: '16:9', fps: 24, content_line_count: 2,
      }));
    }
    if (url === `${BASE}/brief/draft`) {
      return Promise.resolve(jsonResponse({ fields: { amac: 'Başka amaç', ton: 'sisli, sakin', yasaklar: 'logo' } }));
    }
    if (url === `${BASE}/brief` && m === 'PUT') {
      const govde = JSON.parse(String(init?.body));
      st.briefPut = govde;
      st.brief = govde.brief_md;
      return Promise.resolve(jsonResponse({ brief: { slug: 'gece', brief_md: st.brief, anlatim: '', territory: govde.territory } }));
    }
    if (url === `${BASE}/story` && m === 'GET') return Promise.resolve(jsonResponse(story()));
    if (url === `${BASE}/story/sinopsis` && m === 'POST') { st.sinopsis = 'taslak'; return Promise.resolve(jsonResponse(story())); }
    if (url === `${BASE}/story/sinopsis/approve`) { st.sinopsis = 'onayli'; return Promise.resolve(jsonResponse(story())); }
    if (url === `${BASE}/story/sahneler`) {
      st.sahneler = [1, 2].map((no) => ({ id: `s0${no}`, no, baslik: `Sahne ${no}`, perde: 1, detay: false }));
      return Promise.resolve(jsonResponse(story()));
    }
    if (url === `${BASE}/story/senaryo` && m === 'POST') {
      st.detayli = 2;
      st.sahneler = st.sahneler.map((s) => ({ ...s, detay: true, olay: 'olay' }));
      return Promise.resolve(jsonResponse(story()));
    }
    if (url === `${BASE}/continuity` && m === 'GET') return Promise.resolve(jsonResponse({ continuity: st.continuity }));
    if (url === `${BASE}/continuity` && m === 'PUT') {
      st.continuity = JSON.parse(String(init?.body)).continuity;
      return Promise.resolve(jsonResponse({ continuity: st.continuity }));
    }
    if (url === `${BASE}/cast`) return Promise.resolve(jsonResponse({ adaylar: {}, characters: [] }));
    if (url === `${BASE}/continuity/draft`) {
      return Promise.resolve(jsonResponse({
        oneri: { characters: { kaptan: { tr: 'Yaşlı kaptan' } }, locations: { peron: { tr: 'Sisli peron' } } },
        uyarilar: [],
      }));
    }
    if (url === `${BASE}/look-dna` && m === 'GET') return Promise.resolve(jsonResponse(st.look));
    if (url === `${BASE}/look-dna/suggest`) {
      return Promise.resolve(jsonResponse({ dna: { renk_paleti: ['#112233', '#445566'] }, uyarilar: [] }));
    }
    if (url === `${BASE}/look-dna` && m === 'PUT') {
      st.look = { ...st.look, var: true, dna: JSON.parse(String(init?.body)).dna };
      return Promise.resolve(jsonResponse(st.look));
    }
    return Promise.resolve(jsonResponse({}));
  });
  vi.stubGlobal('fetch', fetchMock);
  const sira = () => fetchMock.mock.calls.map(([u, i]) => `${i?.method ?? 'GET'} ${String(u).replace(BASE, '')}`);
  return { fetchMock, sira, st };
}

const seciliSekme = () => screen.getByRole('tab', { selected: true });

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe('Hikâye · Kimlikler ve Look sekmeleri', () => {
  it('sekmeler istenen sırada: Anlatım … Sekanslar, dört kimlik grubu, dört Look bölümü', async () => {
    sahte();
    render(<HikayeEkrani slug="gece" />);
    const seritt = await screen.findByRole('tablist', { name: 'Hikâye sekmeleri' });
    expect(within(seritt).getAllByRole('tab').map((t) => t.textContent?.replace(/\s*\(\d+\)$/, ''))).toEqual([
      'Anlatım', 'Sinopsis', 'Sahneler ve Senaryo', 'Sekanslar',
      'Karakterler', 'Mekânlar', 'Nesneler', 'Işık / Zaman',
      'Görsel Anlatı Profili & Renk Paleti', 'Kamera Dili ve Ritim', 'Lens, Kadraj ve Renk Nötrlüğü', 'Işık Profili',
      'Hiç görünmemesi gerekenler', 'Çekim dili ve kare denetimi',
    ]);
  });
});

describe('Hikâye · Anlatımdan sırayla öner zinciri', () => {
  it("halkaları sırayla çalıştırır, Başlangıç'ın yalnız boş alanlarını kaydeder, onay ve kimlik/Look kaydında yönetmeni bekler", async () => {
    const { sira, st } = sahte();
    render(<HikayeEkrani slug="gece" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Anlatımdan sırayla öner' }));

    // 1) Sinopsis üretilir, zincir yönetmen onayında durur.
    expect(await screen.findByText(/Sinopsisi okuyun; uygunsa onaylayın; not eklemek isteğe bağlıdır/)).toBeInTheDocument();
    expect(seciliSekme()).toHaveTextContent('Sinopsis');
    expect(sira()).not.toContain('POST /story/sinopsis/approve');
    expect(sira()).not.toContain('POST /story/sahneler');
    fireEvent.change(await screen.findByLabelText('Notunuz (isteğe bağlı)'), { target: { value: 'Uygun' } });
    fireEvent.click(screen.getByRole('button', { name: 'Sinopsisi onayla' }));

    // 2) Sahneler, senaryo, kimlik önerisi: zincir "Kimlikleri kaydet"te durur.
    const kimlikKaydet = await screen.findByRole('button', { name: 'Kimlikleri kaydet' }, { timeout: 3000 });
    expect(seciliSekme()).toHaveTextContent('Karakterler');
    expect(screen.getAllByText('Taslaktan').length).toBeGreaterThan(0);
    expect(sira()).not.toContain('PUT /continuity');
    expect(sira()).not.toContain('POST /look-dna/suggest');
    fireEvent.click(kimlikKaydet);

    // 3) Look önerisi dört Look sekmesine gelir, zincir "Look DNA kaydet"te durur.
    expect(await screen.findByText(/Look önerileri dört Look sekmesine dağıtıldı/)).toBeInTheDocument();
    expect(seciliSekme()).toHaveTextContent('Görsel Anlatı Profili & Renk Paleti');
    expect(sira()).not.toContain('PUT /look-dna');
    fireEvent.click(screen.getByRole('button', { name: 'Look DNA kaydet' }));
    expect(await screen.findByText(/Zincir tamamlandı/)).toBeInTheDocument();

    // Başlangıç: yalnız boş alanlar doldu, dolu Amaç ve bölge/lisans korunarak kaydedildi.
    expect(st.briefPut).toEqual({
      brief_md: '# Brief\n- **Amaç:** Gece filmi\n- **Ton / duygu:** sisli, sakin\n- **Yasaklar:** logo',
      territory: ['TR'],
      h3_lisans_kabul: true,
    });
    const yazmalar = sira().filter((c) => !c.startsWith('GET'));
    expect(yazmalar).toEqual([
      'POST /brief/draft',
      'PUT /brief',
      'POST /story/sinopsis',
      'POST /story/sinopsis/approve',
      'POST /story/sahneler',
      'POST /story/senaryo',
      'POST /continuity/draft',
      'PUT /continuity',
      'POST /look-dna/suggest',
      'PUT /look-dna',
    ]);
  });

  it('bir halka hata verirse zincir orada durur ve "Buradan devam et" sunar', async () => {
    const { fetchMock } = sahte();
    const asil = fetchMock.getMockImplementation()!;
    fetchMock.mockImplementation((input, init) => (String(input).endsWith('/story/sinopsis') && init?.method === 'POST'
      ? Promise.resolve(jsonResponse({ detail: 'Model kapalı' }, 503))
      : asil(input, init)));
    render(<HikayeEkrani slug="gece" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Anlatımdan sırayla öner' }));
    expect(await screen.findByText(/Sinopsis: Sinopsis üretilemedi/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Buradan devam et' })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', { name: 'Anlatım' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Anlatımdan sırayla öner' })).toBeEnabled());
  });
});

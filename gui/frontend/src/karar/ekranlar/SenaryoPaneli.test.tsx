import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { HikayeEkrani } from './HikayeEkrani';

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
const BASE = '/api/projects/gece';

const SAHNE = {
  id: 's01', no: 1, baslik: 'Peron', perde: 1, detay: true, olay: 'Tren gelir.', mekan: 'peron', saat: 'gece',
  karakterler: ['kaptan'], nesneler: [], planlar: ['sc01_sh01'], zenginlestirildi: false,
  ses: { ortam: 'rüzgâr', muzik: '', efekt: '' },
  yeni_oneriler: [{ tur: 'nesne', ad: 'fener', neden: 'olayda geçiyor' }],
};

function sahte(sahneler: unknown[] = [SAHNE]) {
  const st = { sahneler, promote: null as unknown, iceAktar: [] as unknown[] };
  const story = () => ({
    anlatim: { var: true, karakter: 30 },
    sinopsis: { durum: 'onayli', model: 'q', zaman: '', onay: { not: 'ok', zaman: '' }, karakter: 40 },
    senaryo: { durum: 'taslak', sahne: st.sahneler.length, detayli: st.sahneler.length, model: 'q', zaman: 'z', onay: null, kaynak: '' },
    sinopsis_metin: 'Gece treni.', sahneler: st.sahneler, yeni_oneriler: [],
  });
  const fetchMock = vi.fn<typeof fetch>((input, init) => {
    const url = String(input);
    const m = init?.method ?? 'GET';
    if (url === `${BASE}/brief`) return Promise.resolve(jsonResponse({ slug: 'gece', brief_md: '', anlatim: 'Gece treni.' }));
    if (url === `${BASE}/story` && m === 'GET') return Promise.resolve(jsonResponse(story()));
    if (url === `${BASE}/story/hazirlik`) {
      return Promise.resolve(jsonResponse({
        planlar: [{ id: 'sc01_sh01', baslik: 'Peron', sure: { sn: 4, varsayilan: false }, kimlik: { mekan: true, saat: true, kisi: false }, isik: false, kamera: 'taslak', ses: true, niyet: false }],
        ozet: { toplam: 1, mekan: 1, saat: 1, kisi: 0, isik: 0, ses: 1, niyet: 0, kamera_taslak: 1, sure_varsayilan: 0 },
        film_kilitleri_sablon: true, olcek: null,
      }));
    }
    if (url.endsWith('/story/promote-suggestions')) {
      st.promote = JSON.parse(String(init?.body));
      return Promise.resolve(jsonResponse({ eklenen: ['fener'], atlanan: [], yazildi: true }));
    }
    if (url === `${BASE}/story/ice-aktar`) {
      st.iceAktar.push(JSON.parse(String(init?.body)));
      return Promise.resolve(jsonResponse({ sahne: 3 }));
    }
    if (url === `${BASE}/story/baglanti`) {
      return Promise.resolve(jsonResponse({
        sayilar: { sahne: 1, plan: 1, karakter: 1, mekan: 1, saat: 1, nesne: 0 }, kullanilmayan: { saat: ['safak'] },
        eksik_kayit: [{ tur: 'nesne', ad: 'fener', sahneler: [1] }], planlar_sahnesiz: [], sahne_planisiz: [], sahne_sessiz: [], detaysiz: [],
      }));
    }
    if (url === `${BASE}/story/plan-taslagi`) return Promise.resolve(jsonResponse({ planlar: [], yazildi: false }));
    if (url === `${BASE}/story/ses-taslagi`) return Promise.resolve(jsonResponse({ sahne: 1, cue: 0, toplam_sn: 4, yazildi: false, uygulandi: false }));
    if (url === `${BASE}/story/coverage-map`) return Promise.resolve(jsonResponse({ toplam_beat: 0, ortulu_beat: 0, eksik_beat_sayisi: 0, kapsama_orani: 1, sahneler: [], uyarilar: [] }));
    if (url.endsWith('/continuity')) return Promise.resolve(jsonResponse({ continuity: { characters: { kaptan: { tr: 'kaptan' } } } }));
    return Promise.resolve(jsonResponse({}));
  });
  vi.stubGlobal('fetch', fetchMock);
  return { fetchMock, st };
}

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

const ac = async () => {
  render(<HikayeEkrani slug="gece" acilis={{ sekme: 'senaryo' }} />);
  await screen.findByLabelText('Sahne 1 başlığı');
};

describe('Hikâye · Sahneler ve Senaryo kartları (eski Studio ile birebir)', () => {
  it('sahne kartı ses notunu, türlü varlık çiplerini ve plan hazırlık çiplerini gösterir; ses notu düzenlenir', async () => {
    sahte();
    await ac();
    expect(screen.getByLabelText('Sahne 1 Ortam sesi')).toHaveValue('rüzgâr');
    fireEvent.change(screen.getByLabelText('Sahne 1 Müzik'), { target: { value: 'alçak yaylılar' } });
    expect(screen.getByRole('button', { name: 'Senaryoyu kaydet' })).toBeEnabled();
    expect(screen.getByTitle('karakter')).toHaveTextContent('kaptan');
    expect(await screen.findByTestId('plan-cipleri')).toBeInTheDocument();
    expect(await screen.findByText(/Hazırlık: mekân 1\/1/)).toBeInTheDocument();
    expect(screen.getByText(/Film kilitleri hâlâ şablon/)).toBeInTheDocument();
  });

  it('kayıtsız öğe çipi (+ ad) öğeyi sunucuda sürekliliğe terfi ettirir', async () => {
    const { st } = sahte();
    await ac();
    fireEvent.click(screen.getByRole('button', { name: '+ fener' }));
    await waitFor(() => expect(st.promote).toEqual({ adlar: ['fener'] }));
    expect(await screen.findByText(/fener süreklilik'e eklendi/)).toBeInTheDocument();
  });

  it('plan listesi sahnelerinde "Sahne ayrıntılarını yaz" kartı çıkar', async () => {
    sahte();
    await ac();
    expect(screen.getByRole('button', { name: 'Sahne ayrıntılarını yaz' })).toBeInTheDocument();
  });

  it('Kontroller açılınca bağlantı denetimi kartları gelir', async () => {
    sahte();
    await ac();
    fireEvent.click(screen.getByText('Kontroller (bağlantı denetimi)'));
    expect(await screen.findByText('Senaryoda geçiyor, süreklilikte yok')).toBeInTheDocument();
    expect(screen.getByText('Süreklilikte var, hiçbir sahnede kullanılmıyor')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Seçilileri terfi et/ })).toBeInTheDocument();
  });

  it('sahne yokken "Mevcut plandan içe aktar" önce önizler, sonra onayla yazar', async () => {
    const { st } = sahte([]);
    render(<HikayeEkrani slug="gece" acilis={{ sekme: 'senaryo' }} />);
    fireEvent.click(await screen.findByRole('button', { name: 'Mevcut plandan içe aktar' }));
    expect(await screen.findByText(/3 plandan 3 sahne kurulabilir/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Yaz' }));
    await waitFor(() => expect(st.iceAktar).toEqual([{}, { yaz: true }]));
  });

  it('Senaryoyu onayla not boşken etkindir ve tıklanınca boş notla istek gönderir', async () => {
    const { fetchMock } = sahte();
    await ac();
    const onayla = screen.getByRole('button', { name: 'Senaryoyu onayla' });
    expect(onayla).toBeEnabled();
    fireEvent.click(onayla);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        `${BASE}/story/senaryo/approve`,
        expect.objectContaining({ method: 'POST', body: JSON.stringify({ not_: '' }) }),
      );
    });
  });
});

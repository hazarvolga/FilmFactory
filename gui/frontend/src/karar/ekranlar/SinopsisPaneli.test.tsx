import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { HikayeEkrani } from './HikayeEkrani';

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
const BASE = '/api/projects/gece';

function sahte(sinopsis: Record<string, unknown>, senaryoSahne = 0) {
  const govdeler: unknown[] = [];
  const story = {
    anlatim: { var: true, karakter: 11 },
    sinopsis: { durum: 'yok', model: '', zaman: '', onay: null, karakter: 0, ...sinopsis },
    senaryo: { durum: 'yok', sahne: senaryoSahne, detayli: 0, model: '', zaman: '', onay: null, kaynak: '' },
    sinopsis_metin: sinopsis.durum === 'yok' || String(sinopsis.durum).startsWith('atlandi') ? '' : 'Gece treni yola çıkar.',
    sahneler: [], yeni_oneriler: [],
  };
  vi.stubGlobal('fetch', vi.fn<typeof fetch>((input, init) => {
    const url = String(input);
    if (url === `${BASE}/brief`) return Promise.resolve(jsonResponse({ slug: 'gece', anlatim: 'Gece treni.', brief_md: '', aspect: '16:9' }));
    if (url === `${BASE}/story`) return Promise.resolve(jsonResponse(story));
    if (url === `${BASE}/story/plan-ice-aktar`) {
      govdeler.push(JSON.parse(String(init?.body)));
      return Promise.resolve(jsonResponse({ planlar: ['sc01_sh01'], sahneler: 1, atlanan: [{ id: 'x', neden: 'boş satır' }], yazildi: false }));
    }
    return Promise.resolve(jsonResponse({}));
  }));
  return govdeler;
}

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe('Hikâye · Sinopsis kartları (eski Studio ile birebir)', () => {
  it('plan listesi türünde: "Plan ve sahneleri oluştur (özetlemeden)" önizler, üzerine yaz seçeneğini gönderir; kısa özet üretilebilir', async () => {
    const govdeler = sahte({ durum: 'atlandi_yapisal' });
    render(<HikayeEkrani slug="gece" acilis={{ sekme: 'sinopsis' }} />);
    fireEvent.click(await screen.findByLabelText(/Var olanların üzerine yaz/));
    fireEvent.click(screen.getByRole('button', { name: 'Plan ve sahneleri oluştur (özetlemeden)' }));
    expect(await screen.findByText(/Önizleme: 1 plan, 1 sahne yazılacak/)).toBeInTheDocument();
    expect(screen.getByText(/atlanacak, boş satır/)).toBeInTheDocument();
    expect(govdeler[0]).toEqual({ yaz: false, yeniden: true });
    expect(screen.getByRole('button', { name: 'İsterseniz kısa özet üret' })).toBeInTheDocument();
  });

  it('plan zaten aktarıldıysa kapalı "Yeniden aktar" bölümü çıkar', async () => {
    sahte({ durum: 'atlandi_yapisal' }, 3);
    render(<HikayeEkrani slug="gece" acilis={{ sekme: 'sinopsis' }} />);
    expect(await screen.findByTestId('plan-aktarildi')).toBeInTheDocument();
    expect(screen.getByText('Yeniden aktar (var olanların üzerine yazar)')).toBeInTheDocument();
  });

  it('sinopsis yokken ne yazılacağını anlatır; halka açıklaması görünür', async () => {
    sahte({ durum: 'yok' });
    render(<HikayeEkrani slug="gece" acilis={{ sekme: 'sinopsis' }} />);
    expect(await screen.findByText(/150-300 kelimelik bir sinopsis yazılır/)).toBeInTheDocument();
    expect(screen.getByText(/Her halka bir öncekine bağlı/)).toBeInTheDocument();
  });

  it('taslakta not alanı isteğe bağlı etiketli, zorunlu ipucu yok; otomatik onaylıysa "Otomatik Onay" rozeti', async () => {
    const { unmount } = render(<></>);
    unmount();
    sahte({ durum: 'taslak' });
    const r = render(<HikayeEkrani slug="gece" acilis={{ sekme: 'sinopsis' }} />);
    expect(await screen.findByLabelText('Notunuz (isteğe bağlı)')).toBeInTheDocument();
    expect(screen.queryByText(/Onay notu zorunlu/)).not.toBeInTheDocument();
    r.unmount();
    vi.unstubAllGlobals();
    sahte({ durum: 'onayli', onay: { not: 'oto', zaman: '', kaynak: 'otomatik' } });
    render(<HikayeEkrani slug="gece" acilis={{ sekme: 'sinopsis' }} />);
    await waitFor(() => expect(screen.getByText('Otomatik Onay')).toBeInTheDocument());
  });
});

import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { HikayeEkrani } from './HikayeEkrani';

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
const BASE = '/api/projects/gece';

function sahte(storyEk: Record<string, unknown> = {}) {
  const story = {
    anlatim: { var: true, karakter: 11 },
    sinopsis: { durum: 'yok', model: '', zaman: '', onay: null, karakter: 0 },
    senaryo: { durum: 'yok', sahne: 0, detayli: 0, model: '', zaman: '', onay: null, kaynak: '' },
    sinopsis_metin: '', sahneler: [], yeni_oneriler: [], ...storyEk,
  };
  const fetchMock = vi.fn<typeof fetch>((input) => {
    const url = String(input);
    if (url === `${BASE}/brief`) {
      return Promise.resolve(jsonResponse({ slug: 'gece', anlatim: 'Gece treni.', aspect: '16:9',
        brief_md: '# Brief\n- **Tür:** Kısa film\n- **Süre hedefi:** 60 sn' }));
    }
    if (url === `${BASE}/story`) return Promise.resolve(jsonResponse(story));
    return Promise.resolve(jsonResponse({}));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe('Hikâye · Anlatım üst kartları (eski Studio ile birebir)', () => {
  it('Temel bilgiler bağlam satırı, karakter sayacı ve kayıt durumu', async () => {
    sahte();
    render(<HikayeEkrani slug="gece" acilis={{ sekme: 'anlatim' }} />);
    expect(await screen.findByTestId('hikaye-baglam')).toHaveTextContent('Tür: Kısa film · 60 sn · 16:9');
    expect(screen.getByText('11 / 30.000 karakter')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Yönetmenin hikâye anlatımı'), { target: { value: 'Gece treni sisli.' } });
    expect(screen.getByText('Kaydedilmedi')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Anlatımı kaydet' }));
    expect(await screen.findByText(/^Kaydedildi · \d\d:\d\d$/)).toBeInTheDocument();
  });

  it('Temel bilgiler değişince eylemli bayat uyarısı: Gözden geçir Senaryo’ya götürür, Şimdilik yoksay gizler', async () => {
    sahte({ temel_hash: 'b', temel_kaynak: 'a' });
    render(<HikayeEkrani slug="gece" acilis={{ sekme: 'anlatim' }} />);
    expect(await screen.findByTestId('temel-bayat')).toHaveTextContent('Temel bilgiler değişti');
    fireEvent.click(screen.getByRole('button', { name: 'Şimdilik yoksay' }));
    await waitFor(() => expect(screen.queryByTestId('temel-bayat')).toBeNull());
  });

  it('uzun anlatımda "Tamamını göster" kutuyu büyütür', async () => {
    sahte();
    render(<HikayeEkrani slug="gece" acilis={{ sekme: 'anlatim' }} />);
    const kutu = await screen.findByLabelText('Yönetmenin hikâye anlatımı');
    fireEvent.change(kutu, { target: { value: Array.from({ length: 20 }, (_, i) => `satır ${i}`).join('\n') } });
    fireEvent.click(screen.getByRole('button', { name: 'Tamamını göster' }));
    expect(Number(kutu.getAttribute('rows'))).toBeGreaterThan(10);
    expect(screen.getByRole('button', { name: 'Küçült' })).toBeInTheDocument();
  });
});

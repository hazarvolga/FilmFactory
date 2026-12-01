import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useRoute } from '../hooks/useRoute';
import { FilmWorkspace } from './FilmWorkspace';
import { baslikMetni, serit } from '../test/akis13';

// Film sayfası yalnız akış tek sayfasıdır; eski adresler akışın ilgili adımına yönlenir.
vi.mock('../components/AutopilotBar', () => ({ AutopilotBar: () => null }));
vi.mock('../components/BriefView', async () => {
  const { createElement } = await import('react');
  return { BriefView: ({ mode }: { mode: string }) => createElement('div', { 'data-testid': `arac-brief-${mode}` }) };
});
vi.mock('../components/KurguView', async () => {
  const { createElement } = await import('react');
  return { KurguView: () => createElement('div', { 'data-testid': 'arac-KurguView' }) };
});

const adim = (id: string, durum: string, sekme: string, alt: string) => ({
  id, ad: `Ad ${id}`, aciklama: '', durum, ozet: '', bagli_adimlar: [], sert_kapi: false,
  kilit: 'sirali', hedef: { sekme, alt }, eylem: 'Devam', onay: false,
});
const SAYFA = {
  adimlar: [adim('temel', 'yapildi', 'brief', 'temel'), adim('gorsel_kurallar', 'bekleniyor', 'mimari', 'rules'),
    adim('kimlikler', 'sirada', 'mimari', 'characters')],
  simdi: 'gorsel_kurallar', toplam: 3, yapilan: 1, kilit: { tumu_acik: false, kayitlar: [] },
  sonraki_ekran: { sekme: 'storyboard', ad: 'Niyet ve storyboard' },
};
const STATE = { title: 'Deneme', aspect: '16:9', fps: 24, territory: ['TR'], gpu_hours_total: 1.5, gui_stages: [] };

let fetchMock: ReturnType<typeof vi.fn>;
beforeEach(() => {
  fetchMock = vi.fn(async (input: string | URL) => {
    const url = String(input);
    const govde = url.endsWith('/akis-sayfa') ? SAYFA : url.endsWith('/state') ? STATE : {};
    return { ok: true, status: 200, statusText: '', text: async () => JSON.stringify(govde) } as Response;
  });
  vi.stubGlobal('fetch', fetchMock);
});
afterEach(() => {
  vi.unstubAllGlobals();
  window.history.replaceState(null, '', '#');
});

/** App'teki bağlantının aynısı: rota → FilmWorkspace, adres yazımı → go. */
function Kabuk() {
  const [route, go] = useRoute();
  if (route.page !== 'film') return null;
  return (
    <FilmWorkspace slug={route.slug} stage={route.stage} onStage={(stage, yerine) => go({ page: 'film', slug: route.slug, stage }, { yerine })}
      telemetry={null} notify={vi.fn()} onJobsChanged={vi.fn()} onProjectsChanged={vi.fn()} />
  );
}

const ac = (hash: string) => {
  window.history.replaceState(null, '', hash);
  return render(<Kabuk />);
};
const menu = serit;
/** Seçili adım: başlık satırı (13 adım + alt sekme adı, ör. "3 Look · Ad gorsel_kurallar"). */
const seciliAd = baslikMetni;
const sayfaOkumalari = () => fetchMock.mock.calls.filter(([u]) => String(u).endsWith('/akis-sayfa')).length;

describe('Film sayfası: yalnız akış tek sayfası', () => {
  it('eski sekme şeridi, eski/yeni görünüm ve "Eski ekranda aç" bağlantıları yok', async () => {
    ac('#/film/f/akis2');
    await menu();
    expect(screen.queryByRole('tablist', { name: 'Film adımları' })).toBeNull();
    expect(screen.queryByRole('link', { name: /Eski görünüm|Yeni görünüm|Eski ekranda aç/ })).toBeNull();
  });

  it('üst çubuk film künyesini (başlık, biçim, Bölge, GPU saati) gösterir', async () => {
    ac('#/film/f/akis2');
    await menu();
    await waitFor(() => expect(screen.getByTestId('akis-ust-bolge')).toHaveTextContent('Bölge TR'));
    expect(screen.getByTestId('akis-ust-gpu')).toHaveTextContent('GPU 1.50 sa');
    expect(screen.getByText('Deneme')).toBeInTheDocument();
  });
});

describe('Eski adresler akışa yönlenir', () => {
  it.each([['#/film/f'], ['#/film/f/akis'], ['#/film/f/olmayan']])('%s varsayılan adımı açar', async (hash) => {
    ac(hash);
    await menu();
    await waitFor(() => expect(seciliAd()).toMatch(/^3 Look · Ad gorsel_kurallar/));
    if (hash !== '#/film/f') await waitFor(() => expect(window.location.hash).toBe('#/film/f/akis2'));
  });

  it('#/film/f/kurgu üretim adımını açar', async () => {
    ac('#/film/f/kurgu');
    expect(await screen.findByTestId('arac-KurguView')).toBeInTheDocument();
    expect(seciliAd()).toMatch(/^9 Kurgu/);
    expect(window.location.hash).toBe('#/film/f/kurgu');
  });

  it('#/film/f/mimari eşleşen hazırlık adımını açar, adres o adımın kimliğine düzelir', async () => {
    ac('#/film/f/mimari');
    await menu();
    await waitFor(() => expect(window.location.hash).toBe('#/film/f/gorsel_kurallar'));
    expect(seciliAd()).toMatch(/^3 Look · Ad gorsel_kurallar/);
  });

  it('sayfa içi bağlantı (#/film/f/kimlikler) o adımı seçer', async () => {
    ac('#/film/f/akis2');
    await menu();
    act(() => { window.location.hash = '#/film/f/kimlikler'; });
    await waitFor(() => expect(seciliAd()).toMatch(/^4 Süreklilik · Ad kimlikler/));
  });
});

describe('Seçim adresi yazar; sayfa yeniden kurulmaz', () => {
  it('menüden seçim adresi değiştirir, adrese dönüş varsayılan adımı seçer; akış yalnız bir kez yüklenir', async () => {
    ac('#/film/f/akis2');
    const nav = await menu();
    await userEvent.click(within(nav).getByRole('button', { name: /^9 Kurgu/ }));
    await waitFor(() => expect(window.location.hash).toBe('#/film/f/kurgu'));
    expect(await screen.findByTestId('arac-KurguView')).toBeInTheDocument();
    act(() => { window.location.hash = '#/film/f/akis2'; });
    await waitFor(() => expect(seciliAd()).toMatch(/^3 Look · Ad gorsel_kurallar/));
    expect(sayfaOkumalari()).toBe(1);
  });
});

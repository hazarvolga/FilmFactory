import { render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { ProjectState, TelemetryData } from '../../types';
import { UretimIcerigi } from './UretimIcerigi';

// Gömülen ekranlar hafif sahtelerle değiştirilir; aldıkları prop'lar kaydedilir.
const { kayit, baglanmalar } = vi.hoisted(() => ({
  kayit: {} as Record<string, Record<string, unknown>[]>,
  baglanmalar: [] as string[],
}));

async function sahte(ad: string) {
  const { createElement, useEffect } = await import('react');
  return (props: Record<string, unknown>) => {
    (kayit[ad] ??= []).push(props);
    useEffect(() => { baglanmalar.push(`${ad}:${String(props.mode ?? '')}`); }, []);
    return createElement('div', { 'data-testid': `arac-${ad}` }, ad);
  };
}

vi.mock('../../components/StoryboardView', async () => ({ StoryboardView: await sahte('StoryboardView') }));
vi.mock('../../components/BesteciView', async () => ({ BesteciView: await sahte('BesteciView') }));
vi.mock('../../components/SesMiksView', async () => ({ SesMiksView: await sahte('SesMiksView') }));
vi.mock('../../components/CekimKuyrukView', async () => ({ CekimKuyrukView: await sahte('CekimKuyrukView') }));
vi.mock('../../components/DailiesView', async () => ({ DailiesView: await sahte('DailiesView') }));
vi.mock('../../components/KurguView', async () => ({ KurguView: await sahte('KurguView') }));
vi.mock('../../components/MasterTeslimView', async () => ({ MasterTeslimView: await sahte('MasterTeslimView') }));

const notify = vi.fn();
const onJobStarted = vi.fn();
const projectState = { title: 'f', aspect: '21:9', gui_stages: [] } as unknown as ProjectState;
const telemetry = { gpu: { busy: false } } as unknown as TelemetryData;
const ORTAK = { slug: 'f', refreshTick: 7, notify, onJobStarted, projectState, telemetry };

const isPropu = { slug: 'f', refreshTick: 7, notify, onJobStarted };
const DURUMLAR: Array<[string, string, Record<string, unknown>]> = [
  ['storyboard', 'StoryboardView', isPropu],
  // adimId verilmezse Animatik sayılır (6. adım).
  ['besteci', 'BesteciView', { ...isPropu, asama: 'animatik' }],
  ['ses', 'SesMiksView', isPropu],
  ['cekim', 'CekimKuyrukView', { slug: 'f', refreshTick: 7, projectState, telemetry, notify, onJobStarted, disSecim: undefined }],
  ['dailies', 'DailiesView', { slug: 'f', refreshTick: 7, aspect: '21:9', notify }],
  ['kurgu', 'KurguView', isPropu],
  ['master', 'MasterTeslimView', { slug: 'f', mode: 'master', refreshTick: 7, notify, onJobStarted }],
  ['lisans', 'MasterTeslimView', { slug: 'f', mode: 'lisans', refreshTick: 7, notify, onJobStarted }],
];
const ADLAR = [...new Set(DURUMLAR.map(([, ad]) => ad))];

// Yan kolonlar salt okunur GET'ler atar: sahte fetch boş yanıt döner.
const istekler: Array<[string, RequestInit | undefined]> = [];
beforeEach(() => {
  istekler.length = 0;
  vi.stubGlobal('fetch', vi.fn(async (u: string, init?: RequestInit) => {
    istekler.push([String(u), init]);
    return { ok: true, status: 200, text: async () => '{}' } as Response;
  }));
});

describe('UretimIcerigi', () => {
  // İlk test: tembel ekran modülü henüz yüklenmemişken orta kolonun yedek metni görünür.
  it('ekran yüklenirken "Yükleniyor…" durumu görünür', async () => {
    render(<UretimIcerigi {...ORTAK} sekme="kurgu" />);
    expect(screen.getAllByRole('status').some((d) => d.textContent === 'Yükleniyor…')).toBe(true);
    expect(await screen.findByTestId('arac-KurguView')).toBeInTheDocument();
  });

  it('cekim: üç bölge çizilir, ekran bugünkü prop\'lar + disSecim alır, yan kolonlar yalnız GET atar', async () => {
    kayit.CekimKuyrukView = [];
    const cekimSecimi = { planlar: ['sc01_sh01'], n: 3 };
    render(<UretimIcerigi {...ORTAK} sekme="cekim" cekimSecimi={cekimSecimi} onSec={vi.fn()} ileri={{ id: 'dailies', ad: '8 Dailies' }} />);
    expect(await screen.findByTestId('arac-CekimKuyrukView')).toBeInTheDocument();
    expect(screen.getByRole('complementary', { name: 'Önceki adımdan gelen' })).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Çekim: bu adımın işi' })).toContainElement(screen.getByTestId('arac-CekimKuyrukView'));
    expect(screen.getByRole('complementary', { name: 'Sonraki adım bunu kullanacak: 8 Dailies' })).toBeInTheDocument();
    const props = kayit.CekimKuyrukView.at(-1) ?? {};
    expect(Object.keys(props).sort()).toEqual(['disSecim', 'notify', 'onJobStarted', 'projectState', 'refreshTick', 'slug', 'telemetry']);
    expect(props.disSecim).toBe(cekimSecimi);
    expect(await screen.findByRole('button', { name: 'Devam → 8 Dailies' })).toBeEnabled();
    expect(await screen.findByText('Henüz take yok. Yine de geçebilirsiniz.')).toBeInTheDocument();
    expect(istekler.length).toBeGreaterThan(0);
    for (const [u, init] of istekler) {
      expect(init?.method ?? 'GET').toBe('GET');
      expect(u).not.toMatch(/\/shoot\/|\/oto\//);
    }
  });

  it.each(DURUMLAR)('%s: üç bölge çizilir, orta kolonda ekran, tek alt eylem', async (sekme, ad) => {
    const { unmount } = render(<UretimIcerigi {...ORTAK} sekme={sekme} onSec={vi.fn()} ileri={{ id: 'uretim:x', ad: 'X' }} />);
    const ekran = await screen.findByTestId(`arac-${ad}`);
    expect(screen.getByRole('complementary', { name: 'Önceki adımdan gelen' })).toBeInTheDocument();
    expect(screen.getByRole('complementary', { name: 'Sonraki adım bunu kullanacak: X' })).toBeInTheDocument();
    expect(screen.getByRole('region', { name: /: bu adımın işi$/ })).toContainElement(ekran);
    expect(screen.getAllByTestId('akis-adim-eylemi')).toHaveLength(1);
    unmount();
  });

  it.each(DURUMLAR)('%s → %s, eski sekmeyle aynı prop\'larla', async (sekme, ad, beklenen) => {
    kayit[ad] = [];
    render(<UretimIcerigi {...ORTAK} sekme={sekme} />);
    expect(await screen.findByTestId(`arac-${ad}`)).toBeInTheDocument();
    for (const baska of ADLAR.filter((a) => a !== ad)) expect(screen.queryByTestId(`arac-${baska}`)).toBeNull();
    const props = kayit[ad][kayit[ad].length - 1];
    expect(Object.keys(props).sort()).toEqual(Object.keys(beklenen).sort());
    for (const [k, v] of Object.entries(beklenen)) expect(props[k]).toBe(v);
  });

  it('DailiesView, projectState yokken aspect anahtarını yine taşır (undefined)', async () => {
    kayit.DailiesView = [];
    render(<UretimIcerigi {...ORTAK} projectState={null} sekme="dailies" />);
    await screen.findByTestId('arac-DailiesView');
    const props = kayit.DailiesView[kayit.DailiesView.length - 1];
    expect('aspect' in props).toBe(true);
    expect(props.aspect).toBeUndefined();
  });

  it('4K Master ile Lisans arasında geçiş ekranı yeniden bağlar (eski sekmelerdeki gibi)', async () => {
    baglanmalar.length = 0;
    const { rerender } = render(<UretimIcerigi {...ORTAK} sekme="master" />);
    await screen.findByTestId('arac-MasterTeslimView');
    rerender(<UretimIcerigi {...ORTAK} sekme="lisans" />);
    await screen.findByTestId('arac-MasterTeslimView');
    expect(baglanmalar).toEqual(['MasterTeslimView:master', 'MasterTeslimView:lisans']);
  });

  it('Animatik ve Skor aynı BesteciView\'in iki ayrı örneği (R15): aynı prop\'lar, geçişte yeniden bağlanır, kendi kolonları', async () => {
    baglanmalar.length = 0;
    kayit.BesteciView = [];
    const { rerender } = render(<UretimIcerigi {...ORTAK} sekme="besteci" adimId="animatik" onSec={vi.fn()} ileri={{ id: 'kilit-1', ad: 'KİLİT 1' }} />);
    expect(await screen.findByRole('region', { name: 'Animatik: bu adımın işi' })).toContainElement(screen.getByTestId('arac-BesteciView'));
    expect(screen.getByRole('complementary', { name: 'Sonraki adım bunu kullanacak: KİLİT 1' })).toBeInTheDocument();
    expect(screen.getAllByText('KİLİT 1 için').length).toBeGreaterThan(0);
    rerender(<UretimIcerigi {...ORTAK} sekme="besteci" adimId="skor" onSec={vi.fn()} ileri={{ id: 'ses', ad: '11 Ses & miks' }} />);
    expect(await screen.findByRole('region', { name: 'Skor: bu adımın işi' })).toContainElement(screen.getByTestId('arac-BesteciView'));
    expect(screen.getAllByText('Ses için').length).toBeGreaterThan(0);
    expect(baglanmalar).toEqual(['BesteciView:', 'BesteciView:']);
    // Ortak prop'lar aynı; yalnız `asama` adıma göre değişir (GAP: Animatik ve Skor ayrı ekran metni).
    for (const p of kayit.BesteciView) expect(Object.keys(p).filter((k) => k !== 'asama').sort()).toEqual(Object.keys(isPropu).sort());
    expect(kayit.BesteciView.map((p) => (p as { asama?: string }).asama)).toEqual(['animatik', 'skor']);
  });

  it('bilinmeyen sekme için yedek ileti gösterir, hiçbir ekran çizilmez', () => {
    render(<UretimIcerigi {...ORTAK} sekme="yok" />);
    expect(screen.getByText('Bu adımın aracı bulunamadı.')).toBeInTheDocument();
    for (const ad of ADLAR) expect(screen.queryByTestId(`arac-${ad}`)).toBeNull();
  });
});

import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { PILOT_STORAGE_KEY } from '../../lib/pilotPref';
import { FilmWorkspace } from '../FilmWorkspace';
import { baslikMetni, seciliAdim } from '../../test/akis13';

const { pilotProplari } = vi.hoisted(() => ({ pilotProplari: [] as Record<string, unknown>[] }));
vi.mock('../../components/AutopilotBar', async () => {
  const { createElement } = await import('react');
  return {
    AutopilotBar: (props: Record<string, unknown> & { onNavigateStage: (s: string) => void; onStateChanged: () => void }) => {
      pilotProplari.push(props);
      const d = (ad: string, f: () => void) => createElement('button', { type: 'button', onClick: f }, ad);
      return createElement('div', { 'data-testid': 'pilot' },
        d('git-storyboard', () => props.onNavigateStage('storyboard')),
        d('otomatik-storyboard', () => (props.onNavigateStage as (s: string, o?: boolean) => void)('storyboard', true)),
        d('git-brief', () => props.onNavigateStage('brief')),
        d('git-bilinmeyen', () => props.onNavigateStage('bilinmeyen')),
        d('git-lisans', () => props.onNavigateStage('lisans')),
        d('git-besteci', () => props.onNavigateStage('besteci')),
        d('durum-degisti', () => props.onStateChanged()));
    },
  };
});
vi.mock('../../components/StoryboardView', async () => {
  const { createElement } = await import('react');
  return { StoryboardView: () => createElement('div', { 'data-testid': 'arac-StoryboardView' }) };
});
vi.mock('../../components/BriefView', async () => {
  const { createElement } = await import('react');
  return { BriefView: () => createElement('div', { 'data-testid': 'arac-BriefView' }) };
});

const adim = (id: string, durum: string, sekme: string) => ({
  id, ad: `Ad ${id}`, aciklama: `${id} açıklaması`, durum, ozet: `${id} özeti`, bagli_adimlar: [], sert_kapi: false,
  kilit: 'sirali', hedef: { sekme, alt: 'x' }, eylem: 'Devam', onay: false,
});
let simdi: string | null = 'kurallar';
let durumlar: Record<string, string> = {};
const sayfa = () => ({
  adimlar: [adim('temel', durumlar.temel ?? 'yapildi', 'brief'), adim('anlatim', durumlar.anlatim ?? 'sirada', 'brief'),
    adim('kurallar', durumlar.kurallar ?? 'bekleniyor', 'mimari'), adim('kimlik', durumlar.kimlik ?? 'sirada', 'mimari')],
  simdi, toplam: 4, yapilan: 1, kilit: { tumu_acik: false, kayitlar: [] }, sonraki_ekran: { sekme: 'storyboard', ad: 'Niyet ve storyboard' },
});

function stub() {
  const f = vi.fn(async (input: string | URL) => {
    const url = String(input);
    const govde = url.endsWith('/akis-sayfa') ? sayfa()
      : url.endsWith('/state') ? { title: 'f', aspect: '16:9', fps: 24, territory: ['TR'], gpu_hours_total: 0, gui_stages: [] }
        : {};
    return { ok: true, status: 200, statusText: '', text: async () => JSON.stringify(govde) } as Response;
  });
  vi.stubGlobal('fetch', f);
  return f;
}
const sayfaOkumalari = (f: ReturnType<typeof stub>) => f.mock.calls.filter(([u]) => String(u).endsWith('/akis-sayfa')).length;
const yazmalar = (f: ReturnType<typeof stub>) => f.mock.calls.filter((c) => { const m = (c as unknown[])[1] as RequestInit | undefined; return m?.method && m.method !== 'GET'; });
const notify = vi.fn();
const onStage = vi.fn();
const ac = () => render(<FilmWorkspace slug="f" stage="akis2" onStage={onStage} telemetry={null} notify={notify} onJobsChanged={vi.fn()} onProjectsChanged={vi.fn()} />);
/** Seçili adım: başlık satırı (13 adım + alt sekme adı, ör. "1 Brief · Ad anlatim"). */
const seciliAd = baslikMetni;

beforeEach(() => { onStage.mockReset(); simdi = 'kurallar'; durumlar = {}; pilotProplari.length = 0; notify.mockReset(); localStorage.clear(); });
afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

describe('Akış tek sayfa: otomatik pilot çubuğu', () => {
  it('varsayılan olarak görünür ve eski çalışma alanıyla aynı prop\'ları alır', async () => {
    stub();
    ac();
    await screen.findByTestId('pilot');
    const p = pilotProplari[pilotProplari.length - 1];
    expect(p.slug).toBe('f');
    expect(p.notify).toBe(notify);
    expect(typeof p.refreshTick).toBe('number');
    for (const k of ['onNavigateStage', 'onJobStarted', 'onStateChanged']) expect(typeof p[k]).toBe('function');
  });

  it('tercih kapalıysa çubuk çizilmez; düğme açık değil olarak işaretlenir', async () => {
    localStorage.setItem(PILOT_STORAGE_KEY, '0');
    stub();
    ac();
    await screen.findByRole('navigation', { name: 'Üretim adımları' });
    expect(screen.queryByTestId('pilot')).toBeNull();
    expect(screen.getByRole('button', { name: 'Otomatik pilot çubuğu ve uyarılar' })).toHaveAttribute('aria-expanded', 'false');
  });

  it('düğme çubuğu gizler/gösterir ve tercihi aynı anahtara yazar', async () => {
    stub();
    ac();
    await screen.findByTestId('pilot');
    const dugme = screen.getByRole('button', { name: 'Otomatik pilot çubuğu ve uyarılar' });
    expect(dugme).toHaveTextContent('Otomatik pilot ▴');
    expect(dugme).toHaveAttribute('aria-expanded', 'true');
    await userEvent.click(dugme);
    expect(screen.queryByTestId('pilot')).toBeNull();
    expect(localStorage.getItem(PILOT_STORAGE_KEY)).toBe('0');
    expect(dugme).toHaveTextContent('Otomatik pilot ▾');
    await userEvent.click(dugme);
    expect(await screen.findByTestId('pilot')).toBeInTheDocument();
    expect(localStorage.getItem(PILOT_STORAGE_KEY)).toBe('1');
  });

  it('onNavigateStage("storyboard") üretim adımını seçer ve adresi geçmişe ekleyerek yazar', async () => {
    stub();
    ac();
    await screen.findByTestId('pilot');
    await userEvent.click(screen.getByRole('button', { name: 'git-storyboard' }));
    expect(await screen.findByTestId('arac-StoryboardView')).toBeInTheDocument();
    expect(seciliAd()).toContain('4 Storyboard');
    expect(seciliAdim()).toMatch(/^4 Storyboard/);
    expect(onStage).toHaveBeenLastCalledWith('storyboard', false);
  });

  it('iş bitince pilotun otomatik gezinmesi adresi geçmişe eklemeden yazar', async () => {
    stub();
    ac();
    await screen.findByTestId('pilot');
    await userEvent.click(screen.getByRole('button', { name: 'otomatik-storyboard' }));
    expect(await screen.findByTestId('arac-StoryboardView')).toBeInTheDocument();
    expect(onStage).toHaveBeenLastCalledWith('storyboard', true);
  });

  it('onNavigateStage("brief"): şimdi brief değilse ilk bitmemiş brief adımı', async () => {
    stub();
    ac();
    await screen.findByTestId('pilot');
    await userEvent.click(screen.getByRole('button', { name: 'git-brief' }));
    await waitFor(() => expect(seciliAd()).toContain('2 Senaryo & Look · Brief'));
  });

  it('onNavigateStage("brief"): şimdi brief adımıysa o; hepsi yapıldıysa ilk brief adımı', async () => {
    simdi = 'anlatim';
    stub();
    const { unmount } = ac();
    await screen.findByTestId('pilot');
    await userEvent.click(screen.getByRole('button', { name: 'git-storyboard' }));
    await userEvent.click(screen.getByRole('button', { name: 'git-brief' }));
    await waitFor(() => expect(seciliAd()).toContain('2 Senaryo & Look · Brief'));
    unmount();
    simdi = null;
    durumlar = { temel: 'yapildi', anlatim: 'yapildi', kurallar: 'yapildi', kimlik: 'yapildi' };
    stub();
    ac();
    await screen.findByTestId('pilot');
    await userEvent.click(screen.getByRole('button', { name: 'git-storyboard' }));
    await userEvent.click(screen.getByRole('button', { name: 'git-brief' }));
    await waitFor(() => expect(seciliAd()).toContain('Ad temel'));
  });

  it('bilinmeyen sekme seçimi değiştirmez ve bildirim gösterir', async () => {
    stub();
    ac();
    await screen.findByTestId('pilot');
    const once = seciliAd();
    await userEvent.click(screen.getByRole('button', { name: 'git-bilinmeyen' }));
    expect(notify).toHaveBeenCalledWith('Pilot hedefi bu sayfada bulunamadı: bilinmeyen');
    expect(seciliAd()).toBe(once);
  });

  it('pilot durumu değişince sayfa bir kez yeniden okunur, seçim değişmez', async () => {
    const f = stub();
    ac();
    await screen.findByTestId('pilot');
    await userEvent.click(screen.getByRole('button', { name: 'git-storyboard' }));
    await screen.findByTestId('arac-StoryboardView');
    await new Promise((r) => setTimeout(r, 50));
    const once = sayfaOkumalari(f);
    const tickOnce = Number(pilotProplari[pilotProplari.length - 1].refreshTick);
    // Sayfa okumaları 5 sn'de bir sınırlıdır: pencere dolmuş gibi saati ileri al.
    const simdiMs = Date.now();
    const dateSpy = vi.spyOn(Date, 'now').mockReturnValue(simdiMs + 6000);
    await userEvent.click(screen.getByRole('button', { name: 'durum-degisti' }));
    await waitFor(() => expect(sayfaOkumalari(f)).toBe(once + 1));
    expect(Number(pilotProplari[pilotProplari.length - 1].refreshTick)).toBeGreaterThan(tickOnce);
    await new Promise((r) => setTimeout(r, 100));
    expect(sayfaOkumalari(f)).toBe(once + 1);
    dateSpy.mockRestore();
    expect(seciliAd()).toContain('4 Storyboard');
  });

  it('açılışta ve gezinmede hiçbir yazma isteği gitmez', async () => {
    const f = stub();
    ac();
    await screen.findByTestId('pilot');
    await userEvent.click(screen.getByRole('button', { name: 'git-storyboard' }));
    await userEvent.click(screen.getByRole('button', { name: 'git-brief' }));
    expect(yazmalar(f)).toEqual([]);
  });

  it('önceden yakalanan onNavigateStage kararlıdır ve güncel adım verisiyle karar verir', async () => {
    const f = stub();
    ac();
    await screen.findByTestId('pilot');
    const eski = pilotProplari[0].onNavigateStage as (s: string) => void;
    await userEvent.click(screen.getByRole('button', { name: 'git-brief' }));
    await waitFor(() => expect(seciliAd()).toContain('2 Senaryo & Look · Brief'));
    expect(new Set(pilotProplari.map((p) => p.onNavigateStage)).size).toBe(1);
    // Veri değişir: anlatim yapıldı, hiçbir brief adımı kalmadı; doğru hedef ilk brief adımı (temel) olur.
    durumlar = { anlatim: 'yapildi' };
    const once = sayfaOkumalari(f);
    vi.spyOn(Date, 'now').mockReturnValue(Date.now() + 6000);
    await userEvent.click(screen.getByRole('button', { name: 'durum-degisti' }));
    await waitFor(() => expect(sayfaOkumalari(f)).toBe(once + 1));
    await waitFor(() => { act(() => eski('brief')); expect(seciliAd()).toContain('Ad temel'); });
    vi.restoreAllMocks();
  });

  it('onNavigateStage("lisans") 12 Teslim\'i, "besteci" (Storyboard onaylı değil) 5 Animatik\'i seçer; adres kanonik', async () => {
    stub();
    ac();
    await screen.findByTestId('pilot');
    await userEvent.click(screen.getByRole('button', { name: 'git-lisans' }));
    await waitFor(() => expect(seciliAdim()).toMatch(/^12 Teslim/));
    expect(onStage).toHaveBeenLastCalledWith('teslim', false);
    await userEvent.click(screen.getByRole('button', { name: 'git-besteci' }));
    await waitFor(() => expect(seciliAdim()).toMatch(/^5 Animatik/));
    expect(onStage).toHaveBeenLastCalledWith('animatik', false);
  });
});

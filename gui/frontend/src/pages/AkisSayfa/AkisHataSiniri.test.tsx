import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi, type MockInstance } from 'vitest';
import { AkisHataSiniri } from './AkisHataSiniri';
import { AkisSayfaGorunumu } from './index';

// Kurgu ekranı çöker; diğer gömülü ekranlar hafif sahtelerdir.
vi.mock('../../components/KurguView', () => ({
  KurguView: () => { throw new Error('kurgu patladı'); },
}));
vi.mock('../../components/StoryboardView', async () => {
  const { createElement } = await import('react');
  return { StoryboardView: () => createElement('div', { 'data-testid': 'arac-StoryboardView' }) };
});
const { bayrak } = vi.hoisted(() => ({ bayrak: { briefBozuk: false } }));
vi.mock('../../components/BriefView', async () => {
  const { createElement } = await import('react');
  return { BriefView: () => {
    if (bayrak.briefBozuk) throw new Error('brief patladı');
    return createElement('div', { 'data-testid': 'arac-BriefView' });
  } };
});

const adim = (id: string, durum: string, sekme: string) => ({
  id, ad: `Ad ${id}`, aciklama: '', durum, ozet: '', bagli_adimlar: [], sert_kapi: false,
  kilit: 'sirali', hedef: { sekme, alt: 'x' }, eylem: 'Devam', onay: false,
});
const SAYFA = {
  adimlar: [adim('temel', 'yapildi', 'brief'), adim('kurallar', 'bekleniyor', 'mimari')],
  simdi: 'kurallar', toplam: 2, yapilan: 1, kilit: { tumu_acik: false, kayitlar: [] },
  sonraki_ekran: { sekme: 'storyboard', ad: 'Niyet ve storyboard' },
};

function stub() {
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
    const govde = String(input).endsWith('/akis-sayfa') ? SAYFA : {};
    return { ok: true, status: 200, statusText: '', text: async () => JSON.stringify(govde) } as Response;
  }));
}

const menu = () => screen.findByRole('navigation', { name: 'Akış adımları' });
let hataSpy: MockInstance;

beforeEach(() => { bayrak.briefBozuk = false; hataSpy = vi.spyOn(console, 'error').mockImplementation(() => undefined); });
afterEach(() => { hataSpy.mockRestore(); vi.unstubAllGlobals(); });

describe('AkisHataSiniri', () => {
  it('çocuk çökünce iletiyi ve "Yeniden dene" düğmesini gösterir; eski ekrana bağlantı yok', () => {
    const Cok = () => { throw new Error('bozuk'); };
    render(<AkisHataSiniri><Cok /></AkisHataSiniri>);
    const uyari = screen.getByRole('alert');
    expect(uyari).toHaveTextContent('Bu adımın ekranı açılamadı: bozuk');
    expect(within(uyari).getByRole('button', { name: 'Yeniden dene' })).toBeInTheDocument();
    expect(screen.queryByRole('link')).toBeNull();
  });

  it('isteğe bağlı ikinci eylem (çekmecede "Kapat") uyarıda çıkar ve çağrılır', async () => {
    const Cok = () => { throw new Error('bozuk'); };
    const kapat = vi.fn();
    render(<AkisHataSiniri eylem={{ metin: 'Kapat', onClick: kapat }}><Cok /></AkisHataSiniri>);
    await userEvent.click(within(screen.getByRole('alert')).getByRole('button', { name: 'Kapat' }));
    expect(kapat).toHaveBeenCalledTimes(1);
  });

  it('"Yeniden dene" çocukları yeniden çizer', async () => {
    let bozuk = true;
    const Belki = () => { if (bozuk) throw new Error('bir kez'); return <p>iyileşti</p>; };
    render(<AkisHataSiniri><Belki /></AkisHataSiniri>);
    expect(screen.getByRole('alert')).toBeInTheDocument();
    bozuk = false;
    await userEvent.click(screen.getByRole('button', { name: 'Yeniden dene' }));
    expect(screen.getByText('iyileşti')).toBeInTheDocument();
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('sifirla değişince hata durumu temizlenir', () => {
    let bozuk = true;
    const Belki = () => { if (bozuk) throw new Error('x'); return <p>temiz</p>; };
    const { rerender } = render(<AkisHataSiniri sifirla="a"><Belki /></AkisHataSiniri>);
    expect(screen.getByRole('alert')).toBeInTheDocument();
    bozuk = false;
    rerender(<AkisHataSiniri sifirla="b"><Belki /></AkisHataSiniri>);
    expect(screen.getByText('temiz')).toBeInTheDocument();
  });
});

describe('Akış tek sayfa: çöken ekran sayfayı karartmaz', () => {
  it('çöken üretim ekranında menü kalır, başka adım seçilip çizilir', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" />);
    const nav = await menu();
    await userEvent.click(within(nav).getByRole('button', { name: /^Kurgu/ }));
    const uyari = await screen.findByRole('alert');
    expect(uyari).toHaveTextContent('Bu adımın ekranı açılamadı: kurgu patladı');
    expect(within(uyari).queryByRole('link')).toBeNull();
    expect(screen.getByRole('navigation', { name: 'Akış adımları' })).toBeInTheDocument();
    await userEvent.click(within(nav).getByRole('button', { name: /^Niyet & Storyboard/ }));
    expect(await screen.findByTestId('arac-StoryboardView')).toBeInTheDocument();
    expect(screen.queryByText(/Bu adımın ekranı açılamadı/)).toBeNull();
  });

  it('çöken hazırlık aracı yalnız kendi bölümünü kapatır; adım değişince sınır temizlenir', async () => {
    bayrak.briefBozuk = true;
    stub();
    render(<AkisSayfaGorunumu slug="f" />);
    const nav = await menu();
    const uyari = await screen.findByRole('alert');
    expect(uyari).toHaveTextContent('Bu adımın ekranı açılamadı: brief patladı');
    expect(within(uyari).queryByRole('link')).toBeNull();
    bayrak.briefBozuk = false;
    await userEvent.click(within(nav).getByRole('button', { name: /Ad temel/ }));
    expect(await screen.findByTestId('arac-BriefView')).toBeInTheDocument();
    expect(screen.queryByText(/açılamadı/)).toBeNull();
  });

  it('pilot çubuğu çökünce sayfa çizilmeye devam eder', async () => {
    stub();
    const Pilot = () => { throw new Error('pilot patladı'); };
    render(<AkisSayfaGorunumu slug="f" pilotGoster pilot={() => <Pilot />} />);
    expect(await menu()).toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent('Otomatik pilot çubuğu açılamadı: pilot patladı');
    expect(screen.getByTestId('akis-baslik')).toBeInTheDocument();
  });
});

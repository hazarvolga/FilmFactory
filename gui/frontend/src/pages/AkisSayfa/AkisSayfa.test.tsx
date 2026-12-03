import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { parseHash } from '../../hooks/useRoute';
import { apiFetch } from '../../api';
import { FilmWorkspace } from '../FilmWorkspace';
import { AkisSayfaGorunumu, durumImzasi } from './index';
import { dialogSahtesiKur, esc } from '../../test/dialogSahte';
import { adimaGit, git, seciliAdim, serit } from '../../test/akis13';

/** Yan kolonun özet (daraltma) düğmesi: başlık satırına taşınır; `aria-controls` ile kolonun içeriğine bağlıdır. */
function ozetDugmesi(yan: HTMLElement): HTMLElement | undefined {
  return Array.from(document.querySelectorAll<HTMLElement>('button[aria-controls]'))
    .find((b) => yan.contains(document.getElementById(b.getAttribute('aria-controls') ?? '')));
}

/** Yan kolonlar ilk kullanımda kapalı başlar: ayrıntıdaki düğmeler için önce özet düğmesine tıklanır. */
async function yanAc(yan: HTMLElement) {
  const d = ozetDugmesi(yan);
  if (d && d.getAttribute('aria-expanded') === 'false') await userEvent.click(d);
}

/** Başlığın kendi metni (adım adı, kilit, durum); başlığa taşınan yan kolon özetleri hariç. */
function baslikKendi(): string {
  const b = screen.getByTestId('akis-baslik').cloneNode(true) as HTMLElement;
  b.querySelector('.akis-baslik-yanlar')?.remove();
  return b.textContent ?? '';
}

// Gömülen üretim ekranları hafif sahtelerle değiştirilir; aldıkları prop'lar kaydedilir.
const { aracProplari } = vi.hoisted(() => ({ aracProplari: {} as Record<string, Record<string, unknown>[]> }));
async function sahteArac(ad: string) {
  const { createElement } = await import('react');
  return (props: Record<string, unknown>) => {
    (aracProplari[ad] ??= []).push(props);
    return createElement('div', { 'data-testid': `arac-${ad}` }, ad);
  };
}
vi.mock('../../components/StoryboardView', async () => ({ StoryboardView: await sahteArac('StoryboardView') }));
vi.mock('../../components/BesteciView', async () => ({ BesteciView: await sahteArac('BesteciView') }));
vi.mock('../../components/SesMiksView', async () => ({ SesMiksView: await sahteArac('SesMiksView') }));
vi.mock('../../components/CekimKuyrukView', async () => ({ CekimKuyrukView: await sahteArac('CekimKuyrukView') }));
vi.mock('../../components/DailiesView', async () => ({ DailiesView: await sahteArac('DailiesView') }));
vi.mock('../../components/KurguView', async () => ({ KurguView: await sahteArac('KurguView') }));
vi.mock('../../components/MasterTeslimView', async () => ({ MasterTeslimView: await sahteArac('MasterTeslimView') }));

const adim = (id: string, ad: string, durum: string, sekme: string, ek: object = {}) => ({
  id, ad, aciklama: `${ad} açıklaması`, durum, ozet: `${ad} özeti`, bagli_adimlar: [], sert_kapi: false,
  kilit: 'sirali', hedef: { sekme, alt: 'x' }, eylem: 'Devam', onay: false, ...ek,
});

const SAYFA = {
  adimlar: [
    adim('temel', 'Temel bilgiler', 'yapildi', 'brief'),
    adim('anlatim', 'Anlatım', 'yapildi', 'brief'),
    adim('gorsel_kurallar', 'Ton ve stil', 'bekleniyor', 'mimari', { onay: true }),
    adim('sahneler', 'Sahneler', 'eskimis', 'brief'),
    adim('kimlikler', 'Kadro ve mekânlar', 'sirada', 'mimari'),
    adim('senaryo', 'Senaryo', 'sirada', 'brief'),
    adim('gorsel_kimlik', 'Önizleme ve kilit', 'sirada', 'mimari'),
    adim('kapilar', 'Kapılar', 'sirada', 'lisans', { sert_kapi: true }),
  ],
  simdi: 'gorsel_kurallar', toplam: 8, yapilan: 2, kilit: { tumu_acik: false, kayitlar: [] },
  sonraki_ekran: { sekme: 'storyboard', ad: 'Niyet ve storyboard' },
};

// Gömülü araç (BriefView) kendi uçlarını çağırır; sayfa gövdesi onlara verilmez.
const GOMULU_ARAC = ['/brief', '/story', '/continuity', '/look-dna', '/models'];
const GOMULU_ARAC_GOVDE: Record<string, unknown> = {
  brief: { brief_md: '# Brief: f\n\n- Amaç (bu film ne işe yarayacak): Mimari\n- Süre hedefi: 30 sn\n- Platform ve en-boy oranı: YouTube 16:9\n- Gösterim bölgesi: TR\n- Kurgu modu: standart', content_line_count: 0, territory: ['TR'], h3_lisans_kabul: false, brief_gate_error: '', h3_gate_error: '' },
  story: { anlatim: { var: false, karakter: 0 }, sinopsis: { durum: 'yok', model: '', zaman: '', onay: null, karakter: 0 },
    senaryo: { durum: 'yok', sahne: 0, detayli: 0, model: '', zaman: '', onay: null, kaynak: '' }, sinopsis_metin: '', sahneler: [], yeni_oneriler: [] },
  continuity: { continuity: {} },
  'look-dna': { var: false, kilitli: false, dna: {}, sablon: {}, uyarilar: [] },
  models: { roles: [], cache_only: [] },
};

type Cevap = { ok?: boolean; status?: number; govde: unknown };

function stub(cevap: (url: string, init?: RequestInit) => Cevap = () => ({ govde: SAYFA })) {
  const f = vi.fn(async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    const c = url.endsWith('/state')
      ? { govde: { title: 'f', aspect: '16:9', fps: 24, territory: ['TR'], gpu_hours_total: 0, gui_stages: [] } }
      : !(init?.method === 'PUT' && url.endsWith('/brief')) && GOMULU_ARAC.some((u) => url.endsWith(u)) ? { govde: GOMULU_ARAC_GOVDE[url.split('/').pop() ?? ''] ?? {} }
        : cevap(url, init);
    const ok = c.ok ?? true;
    return { ok, status: c.status ?? (ok ? 200 : 500), statusText: '', text: async () => JSON.stringify(c.govde) } as Response;
  });
  vi.stubGlobal('fetch', f);
  return f;
}

const menu = serit;

describe('Eski sunucu yükü (sonraki_ekran yok)', () => {
  const eski = (simdi: string | null) => { const { sonraki_ekran: _yok, ...geri } = SAYFA; void _yok; return { ...geri, simdi }; };
  it.each([['gorsel_kurallar'], [null]])('simdi=%s: sayfa çökmez, 12 adım + 2 kapı, "→" ana düğmesi yok', async (simdi) => {
    stub(() => ({ govde: eski(simdi) }));
    render(<AkisSayfaGorunumu slug="f" />);
    const nav = await menu();
    expect(within(nav).getAllByRole('button')).toHaveLength(14);
    // simdi=null: açılış üretim adımıdır, alt eylem üç kolonun tek eylemidir (eski çubuk yok).
    const cubuk = screen.queryByTestId('akis-aksiyon') ?? screen.getByTestId('akis-adim-eylemi');
    expect(within(cubuk).queryByRole('button', { name: /Niyet ve storyboard/ })).toBeNull();
  });
});

describe('Akış tek sayfa kabuğu', () => {
  it('şeritte 4 faz, 12 adım + K1/K2, yalnız biri "sizden bekleniyor"; başlangıçta şimdiki adımın 12 adımı seçili', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" />);
    const nav = await menu();
    const dugmeler = within(nav).getAllByRole('button');
    expect(dugmeler).toHaveLength(14);
    const say = (g: string) => within(within(nav).getByRole('group', { name: g })).getAllByRole('button').length;
    expect([say('Geliştirme'), say('Ön prodüksiyon'), say('Prodüksiyon'), say('Post')]).toEqual([2, 3, 3, 4]);
    expect(dugmeler.filter((d) => /sizden bekleniyor/.test(d.getAttribute('aria-label') ?? ''))).toHaveLength(1);
    const secili = dugmeler.filter((d) => d.getAttribute('aria-current') === 'step');
    expect(secili).toHaveLength(1);
    expect(secili[0]).toHaveAccessibleName(/^2 Senaryo & Look, .*sizden bekleniyor$/);
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('2 Senaryo & Look · Anayasa');
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Ton ve stil açıklaması');
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Şimdi · adım 2/12');
  });

  it('yapıldı adımında görünür yazı yok ama durum ekran okuyucuya söylenir (Brief: iki alt adım yapıldı → tamam)', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" />);
    const brief = within(await menu()).getByRole('button', { name: /^1 Başlangıç/ });
    expect(brief).toHaveClass('s13-onayli');
    expect(brief).toHaveAccessibleName('1 Başlangıç, tamam');
    expect(brief).not.toHaveTextContent(/tamam/);
  });

  it('yapılmış adımda orta kolonda "Bu adım yapıldı" şeridi yok: durum başlık satırında bir kez yazar', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" adres="temel" />);
    await screen.findByRole('tab', { name: 'Temel bilgiler' });
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Yapıldı · adım 1/12');
    expect(screen.queryByText('Bu adım yapıldı.')).toBeNull();
  });

  it('eskimiş adım turuncu durum sınıfını taşır', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" />);
    const senaryo = within(await menu()).getByRole('button', { name: /^2 Senaryo/ });
    expect(senaryo).toHaveClass('s13-eskimis');
    expect(senaryo).toHaveTextContent(/eskimiş/i);
    expect(senaryo).toHaveAttribute('title', 'Sahneler: bir üst adım sonradan değişti');
  });

  it('sırada adım seçilince neden ve "Kilidi aç" görünür; başlıkta durum etiketi', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" />);
    await git('Senaryo');
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('2 Senaryo & Look');
    expect(screen.getByRole('tab', { name: 'Senaryo' })).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Sırada · adım 2/12');
    expect(screen.getByTestId('akis-baslik')).not.toHaveTextContent('Şimdi');
    expect(screen.getAllByText(/Önce: Ton ve stil/).length).toBeGreaterThan(0);
    expect(screen.getByRole('button', { name: 'Kilidi aç' })).toBeInTheDocument();
  });

  it('bir adımda yazılan onay notu başka adıma geçince temizlenir', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" />);
    const alan = await screen.findByLabelText('Yönetmen notu (isteğe bağlı)');
    await userEvent.type(alan, 'benim notum');
    await git('Senaryo');
    expect((screen.getByLabelText('Yönetmen notu (isteğe bağlı)') as HTMLTextAreaElement).value).toBe('');
    await git('Ton ve stil');
    expect((screen.getByLabelText('Yönetmen notu (isteğe bağlı)') as HTMLTextAreaElement).value).toBe('');
  });

  it('sert kapı adımında kilit açma sunulmaz', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" />);
    await git('Kapılar');
    expect(screen.queryByRole('button', { name: 'Kilidi aç' })).toBeNull();
    expect(screen.getByText(/sert kapı/i)).toBeInTheDocument();
  });

  it('kilit açma boş gerekçeyle gönderilmez; gerekçeyle PUT gider', async () => {
    const f = stub((url, init) => (init?.method === 'PUT' ? { govde: SAYFA } : { govde: SAYFA }));
    render(<AkisSayfaGorunumu slug="f" />);
    await git('Senaryo');
    await userEvent.click(screen.getByRole('button', { name: 'Kilidi aç' }));
    await userEvent.click(screen.getByRole('button', { name: 'Gerekçeyle aç' }));
    expect(screen.getByRole('alert')).toHaveTextContent(/gerekçe/i);
    const putVar = () => f.mock.calls.some(([, i]) => (i as RequestInit | undefined)?.method === 'PUT');
    expect(putVar()).toBe(false);
    await userEvent.type(screen.getByLabelText(/Kilidi açma gerekçesi/), '  sahneleri önceden görmek istiyorum ');
    await userEvent.click(screen.getByRole('button', { name: 'Gerekçeyle aç' }));
    const put = f.mock.calls.find(([, i]) => (i as RequestInit | undefined)?.method === 'PUT');
    expect(put).toBeDefined();
    expect(String(put![0])).toBe('/api/projects/f/akis-kilit');
    expect(JSON.parse(String((put![1] as RequestInit).body))).toEqual({ adim: 'senaryo', acik: true, neden: 'sahneleri önceden görmek istiyorum' });
  });

  it('kilidi açık sırada adımda "Kilidi geri kapat" görünür; tıklanınca PUT gider ve düğme kaybolur', async () => {
    const acik = { ...SAYFA, adimlar: SAYFA.adimlar.map((a) => (a.id === 'senaryo' ? { ...a, kilit: 'acik' } : a)) };
    const f = stub((_u, init) => ({ govde: init?.method === 'PUT' ? SAYFA : acik }));
    render(<AkisSayfaGorunumu slug="f" />);
    await git('Senaryo');
    const kilitDugme = await screen.findByRole('button', { name: 'Kilidi geri kapat' });
    // Çok altlı adımda "Kilidi geri kapat" üst sekme satırının sağındadır (durum şeridinde yinelenmez).
    expect(kilitDugme.closest('.akis-altsekmeler-sag')).not.toBeNull();
    expect(document.querySelector('.akis-serit.s-sirada')).toBeNull();
    await userEvent.click(kilitDugme);
    const put = f.mock.calls.find(([, i]) => (i as RequestInit | undefined)?.method === 'PUT');
    expect(JSON.parse(String((put![1] as RequestInit).body))).toEqual({ adim: 'senaryo', acik: false, neden: 'Kilit geri kapatıldı' });
    expect(screen.queryByRole('button', { name: 'Kilidi geri kapat' })).toBeNull();
    expect(screen.getByRole('button', { name: 'Kilidi aç' })).toBeInTheDocument();
  });

  it('geri kapatma hata verirse uyarı gösterilir', async () => {
    const acik = { ...SAYFA, adimlar: SAYFA.adimlar.map((a) => (a.id === 'senaryo' ? { ...a, kilit: 'acik' } : a)) };
    stub((_u, init) => (init?.method === 'PUT' ? { ok: false, govde: { detail: 'kapatılamadı' } } : { govde: acik }));
    render(<AkisSayfaGorunumu slug="f" />);
    await git('Senaryo');
    const kilitDugme = await screen.findByRole('button', { name: 'Kilidi geri kapat' });
    // Çok altlı adımda "Kilidi geri kapat" üst sekme satırının sağındadır (durum şeridinde yinelenmez).
    expect(kilitDugme.closest('.akis-altsekmeler-sag')).not.toBeNull();
    expect(document.querySelector('.akis-serit.s-sirada')).toBeNull();
    await userEvent.click(kilitDugme);
    expect(await screen.findByRole('alert')).toHaveTextContent('kapatılamadı');
  });

  it('sert kapı adımında ve kilidi sıralı adımda "Kilidi geri kapat" görünmez', async () => {
    const acik = { ...SAYFA, adimlar: SAYFA.adimlar.map((a) => (a.id === 'kapilar' ? { ...a, kilit: 'acik' } : a)) };
    stub(() => ({ govde: acik }));
    render(<AkisSayfaGorunumu slug="f" />);
    await git('Kapılar');
    expect(screen.queryByRole('button', { name: 'Kilidi geri kapat' })).toBeNull();
    await git('Senaryo');
    expect(screen.queryByRole('button', { name: 'Kilidi geri kapat' })).toBeNull();
  });

  it('çalışma alanı özeti gösterir (eski ekran bağlantısı yok); alt eylem şimdiki adıma döndürür, Geri ve Devam 12 sırasında', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" />);
    await git('Kadro ve mekânlar');
    expect(screen.getByText('Kadro ve mekânlar özeti')).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /Eski ekranda aç/ })).toBeNull();
    expect(screen.queryByTestId('akis-aksiyon')).toBeNull();
    const cubuk = () => screen.getByTestId('akis-adim-eylemi');
    await userEvent.click(within(cubuk()).getByRole('button', { name: 'Şimdiki adıma dön: Ton ve stil' }));
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Şimdi · adım 2/12');
    await userEvent.click(within(cubuk()).getByRole('button', { name: '← Geri: 1 Başlangıç' }));
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('1 Başlangıç · Temel bilgiler');
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Yapıldı · adım 1/12');
    await git('Kadro ve mekânlar');
    await userEvent.click(within(cubuk()).getByRole('button', { name: 'Devam → 4 Storyboard' }));
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('4 Storyboard');
    expect(await screen.findByTestId('arac-StoryboardView')).toBeInTheDocument();
  });

  it('onay gereken adımda alt düğme "Onaya git → 3 Süreklilik": onay alt sekmesine geçer, odak not alanında, onay isteği GİTMEZ (R12)', async () => {
    const f = stub();
    render(<AkisSayfaGorunumu slug="f" />);
    await git('Sahneler');
    const once = f.mock.calls.length;
    await userEvent.click(within(screen.getByTestId('akis-adim-eylemi')).getByRole('button', { name: 'Onaya git → 3 Süreklilik' }));
    await waitFor(() => expect(document.activeElement).toBe(screen.getByLabelText('Yönetmen notu (isteğe bağlı)')));
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Senaryo açıklaması');
    expect(screen.getByRole('tab', { name: 'Senaryo' })).toHaveAttribute('aria-selected', 'true');
    expect(f.mock.calls.slice(once).filter(([, i]) => (i as RequestInit | undefined)?.method)).toHaveLength(0);
  });

  /** Sinopsis taslağı onay bekler; Anlatım ve Sinopsis gerçek sunucudaki gibi hikâye panellerini açar. */
  function sinopsisTaslagi() {
    const hedef = (hikaye_sekmesi: string) => ({ sekme: 'brief', alt: 'hikaye', hikaye_sekmesi });
    const f = stub(() => ({ govde: { ...SAYFA, adimlar: SAYFA.adimlar.map((a) => (a.id === 'sahneler' ? { ...a, hedef: hedef('sinopsis') }
      : a.id === 'anlatim' ? { ...a, hedef: hedef('anlatim') } : a)) } }));
    const asil = f.getMockImplementation()!;
    const taslak = { ...(GOMULU_ARAC_GOVDE.story as object), sinopsis: { durum: 'taslak', model: '', zaman: '', onay: null, karakter: 20 },
      sinopsis_metin: 'Kule ve marangoz arasında bir gece.' };
    const g = vi.fn(async (input: string | URL, init?: RequestInit) => (String(input).endsWith('/story') && !init?.method
      ? ({ ok: true, status: 200, statusText: '', text: async () => JSON.stringify(taslak) } as Response)
      : asil(input, init)));
    vi.stubGlobal('fetch', g);
    return g;
  }
  const yazanCagrilar = (g: ReturnType<typeof vi.fn>, once: number) => g.mock.calls.slice(once).filter(([, i]) => (i as RequestInit | undefined)?.method);

  it('Sinopsis taslağı onay bekliyorken "Onaya git → 3 Süreklilik" sekmeyi değiştirmez: odak Sinopsis onay notunda (R12)', async () => {
    const g = sinopsisTaslagi();
    render(<AkisSayfaGorunumu slug="f" />);
    await git('Sahneler');
    const not = await screen.findByRole('textbox', { name: 'Onay notu' });
    const once = g.mock.calls.length;
    await userEvent.click(within(screen.getByTestId('akis-adim-eylemi')).getByRole('button', { name: 'Onaya git → 3 Süreklilik' }));
    await waitFor(() => expect(document.activeElement).toBe(not));
    expect(screen.getByRole('tab', { name: 'Senaryo' })).toHaveAttribute('aria-selected', 'false');
    expect(yazanCagrilar(g, once)).toHaveLength(0);
  });

  it('Anlatım sekmesindeyken sinopsis onay bekliyorsa "Onaya git" Senaryo\'ya değil Sinopsis\'e gider, odak onun notunda (R12)', async () => {
    const g = sinopsisTaslagi();
    render(<AkisSayfaGorunumu slug="f" />);
    await git('Sahneler');
    await userEvent.click(screen.getByRole('tab', { name: 'Brief' }));
    expect(screen.getByRole('tab', { name: 'Brief' })).toHaveAttribute('aria-selected', 'true');
    const once = g.mock.calls.length;
    await userEvent.click(within(screen.getByTestId('akis-adim-eylemi')).getByRole('button', { name: 'Onaya git → 3 Süreklilik' }));
    await waitFor(() => expect(screen.getByRole('tab', { name: 'Sinopsis' })).toHaveAttribute('aria-selected', 'true'));
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole('textbox', { name: 'Onay notu' })));
    expect(yazanCagrilar(g, once)).toHaveLength(0);
  });

  it('Müzik sırası sekmesindeyken de sinopsis onay bekliyorsa "Onaya git" Sinopsis\'e gider (R12)', async () => {
    const g = sinopsisTaslagi();
    render(<AkisSayfaGorunumu slug="f" />);
    await git('Sahneler');
    await userEvent.click(screen.getByRole('tab', { name: 'Müzik sırası' }));
    const once = g.mock.calls.length;
    await userEvent.click(within(screen.getByTestId('akis-adim-eylemi')).getByRole('button', { name: 'Onaya git → 3 Süreklilik' }));
    await waitFor(() => expect(screen.getByRole('tab', { name: 'Sinopsis' })).toHaveAttribute('aria-selected', 'true'));
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole('textbox', { name: 'Onay notu' })));
    expect(yazanCagrilar(g, once)).toHaveLength(0);
  });

  it('yüklenirken ve hata olunca Türkçe ileti gösterir', async () => {
    stub(() => ({ ok: false, status: 500, govde: { detail: 'sunucu düştü' } }));
    render(<AkisSayfaGorunumu slug="f" />);
    expect(screen.getByText(/Akış yükleniyor/)).toBeInTheDocument();
    expect(await screen.findByRole('alert')).toHaveTextContent(/Akış yüklenemedi: sunucu düştü/);
    expect(screen.getByRole('button', { name: 'Yeniden dene' })).toBeInTheDocument();
  });

  it('"Yeniden dene": tıklanınca "Yükleniyor…" görünür, düğme kilitlenir; başarıda veri gelir', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      let n = 0;
      stub(() => (n++ === 0 ? { ok: false, status: 500, govde: { detail: 'sunucu düştü' } } : { govde: SAYFA }));
      render(<AkisSayfaGorunumu slug="f" />);
      const dene = await screen.findByRole('button', { name: 'Yeniden dene' });
      await userEvent.click(dene);
      expect(screen.getByRole('status')).toHaveTextContent('Yükleniyor…');
      expect(screen.getByRole('button', { name: 'Yeniden dene' })).toBeDisabled();
      await act(async () => { await vi.advanceTimersByTimeAsync(5100); });
      expect(await menu()).toBeInTheDocument();
      expect(screen.queryByRole('button', { name: 'Yeniden dene' })).not.toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });

  it('"Yeniden dene" yine hata verirse hata ve düğme geri gelir', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      stub(() => ({ ok: false, status: 500, govde: { detail: 'sunucu düştü' } }));
      render(<AkisSayfaGorunumu slug="f" />);
      await userEvent.click(await screen.findByRole('button', { name: 'Yeniden dene' }));
      expect(screen.getByRole('status')).toHaveTextContent('Yükleniyor…');
      await act(async () => { await vi.advanceTimersByTimeAsync(5100); });
      expect(await screen.findByRole('alert')).toHaveTextContent(/Akış yüklenemedi: sunucu düştü/);
      expect(screen.getByRole('button', { name: 'Yeniden dene' })).toBeEnabled();
    } finally {
      vi.useRealTimers();
    }
  });

  it('yenilemede hata olursa önceki veri korunur ve uyarı gösterilir', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      let n = 0;
      stub(() => (n++ === 0 ? { govde: SAYFA } : { ok: false, status: 500, govde: { detail: 'bağlantı koptu' } }));
      render(<AkisSayfaGorunumu slug="f" />);
      await menu();
      await act(async () => { window.dispatchEvent(new Event('focus')); await vi.advanceTimersByTimeAsync(5100); });
      expect(await screen.findByRole('alert')).toHaveTextContent('Güncel durum alınamadı: bağlantı koptu');
      expect(screen.getByRole('navigation', { name: 'Üretim adımları' })).toBeInTheDocument();
      expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Ton ve stil');
    } finally {
      vi.useRealTimers();
    }
  });

  it('"Eski görünüm" bağlantısı yok ve görünüm tercihi yazılmaz', async () => {
    window.localStorage.clear();
    stub();
    render(<AkisSayfaGorunumu slug="f" />);
    await menu();
    expect(screen.queryByRole('link', { name: 'Eski görünüm' })).toBeNull();
    expect(window.localStorage.getItem('filmfactory.akisGorunum')).toBeNull();
  });
});

describe('Tüm adımlar tamam ve kaybolan seçim', () => {
  const HEPSI = {
    ...SAYFA, simdi: null, yapilan: 8,
    adimlar: SAYFA.adimlar.map((a) => ({ ...a, durum: 'yapildi', onay: false })),
  };

  it('simdi null: çökmez, ilk üretim adımı seçili (gui_stages yok), hazırlık adımı "Yapıldı · adım 2/12", "Şimdiki adıma dön" yok, üst çubuk "sizden beklenen adım yok" (omurga bitmeden tamam demez)', async () => {
    stub(() => ({ govde: HEPSI }));
    render(<AkisSayfaGorunumu slug="f" />);
    const nav = await menu();
    const secili = within(nav).getAllByRole('button').filter((d) => d.getAttribute('aria-current') === 'step');
    expect(secili).toHaveLength(1);
    expect(secili[0]).toHaveAccessibleName(/^4 Storyboard/);
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('adım 4/12');
    // Geliştirme bütünüyle onaylı ve seçili adımı içermiyor: tek düğmeye daralır.
    expect(within(nav).getByRole('button', { name: /Geliştirme ✓ 2\/2/ })).toHaveAttribute('aria-expanded', 'false');
    await git('Ton ve stil');
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Yapıldı · adım 2/12');
    expect(screen.queryByRole('button', { name: /Şimdiki adıma dön/ })).not.toBeInTheDocument();
    expect(screen.getByText(/sizden beklenen adım yok/)).toBeInTheDocument();
  });

  it('seçili adım yeni veride yoksa şimdiki adıma düşer', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      let n = 0;
      const AZ = { ...SAYFA, adimlar: SAYFA.adimlar.filter((a) => a.id !== 'sahneler'), toplam: 7 };
      stub(() => ({ govde: n++ === 0 ? SAYFA : AZ }));
      render(<AkisSayfaGorunumu slug="f" />);
      await git('Sahneler');
      expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Sinopsis');
      await act(async () => { window.dispatchEvent(new Event('focus')); await vi.advanceTimersByTimeAsync(5100); });
      await waitFor(() => expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Ton ve stil'));
      expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Şimdi · adım 2/12');
      expect(seciliAdim()).toMatch(/^2 Senaryo & Look/);
    } finally {
      vi.useRealTimers();
    }
  });
});

describe('Eylem sonrası sıradaki adıma yönlendirme', () => {
  const ILERI = { ...SAYFA, simdi: 'sahneler', yapilan: 3, adimlar: SAYFA.adimlar.map((a) => (a.id === 'gorsel_kurallar' ? { ...a, durum: 'yapildi' } : a)) };
  const kur = () => {
    let onaylandi = false;
    const f = stub((url, init) => {
      if (init?.method === 'POST') { onaylandi = true; return { govde: {} }; }
      return { govde: onaylandi ? ILERI : SAYFA };
    });
    return f;
  };
  const seciliBaslik = () => screen.getByTestId('akis-baslik');

  it('onay sonrası yenileme yeni şimdiyi getirince seçim ilerler; ileti ve "Geri dön" görünür; "Geri dön" geri alır', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      kur();
      render(<AkisSayfaGorunumu slug="f" />);
      await menu();
      await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
      await act(async () => { await vi.advanceTimersByTimeAsync(5100); });
      expect(await screen.findByText('Sıradaki adıma geçildi: Sahneler')).toBeInTheDocument();
      expect(seciliBaslik()).toHaveTextContent('2 Senaryo & Look · Sinopsis');
      expect(seciliBaslik()).toHaveTextContent('Şimdi · adım 2/12');
      await userEvent.click(screen.getByRole('button', { name: 'Geri dön: Ton ve stil' }));
      expect(seciliBaslik()).toHaveTextContent('Ton ve stil');
      expect(screen.queryByText(/Sıradaki adıma geçildi/)).toBeNull();
      expect(screen.queryByRole('button', { name: /Geri dön:/ })).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it('ileti, kullanıcı başka adım seçince kaybolur', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      kur();
      render(<AkisSayfaGorunumu slug="f" />);
      await menu();
      await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
      await act(async () => { await vi.advanceTimersByTimeAsync(5100); });
      await screen.findByText('Sıradaki adıma geçildi: Sahneler');
      await git('Senaryo');
      expect(screen.queryByText(/Sıradaki adıma geçildi/)).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it('odak yenilemesi farklı şimdi getirse de seçim yerinde kalır', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      let n = 0;
      stub(() => ({ govde: n++ === 0 ? SAYFA : ILERI }));
      render(<AkisSayfaGorunumu slug="f" />);
      await menu();
      await act(async () => { window.dispatchEvent(new Event('focus')); await vi.advanceTimersByTimeAsync(5100); });
      expect(n).toBeGreaterThan(1);
      expect(seciliBaslik()).toHaveTextContent('Ton ve stil');
      expect(screen.queryByText(/Sıradaki adıma geçildi/)).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });
});

describe('Eylem sonrası yönlendirme: veriye bağlılık', () => {
  const yap = (sayfa: typeof SAYFA, simdi: string, ek: Record<string, object> = {}) => ({
    ...sayfa, simdi,
    adimlar: sayfa.adimlar.map((a) => ({ ...a, ...(ek[a.id] ?? {}) })),
  });
  const ILERI = yap(SAYFA, 'sahneler', { gorsel_kurallar: { durum: 'yapildi' } });
  const baslik = () => screen.getByTestId('akis-baslik');
  const zamanli = async (govde: () => Promise<void>) => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try { await govde(); } finally { vi.useRealTimers(); }
  };
  const ilerle = (ms = 5100) => act(async () => { await vi.advanceTimersByTimeAsync(ms); });
  const mesaj = () => screen.queryByText(/Sıradaki adıma geçildi/);
  const postlar = (f: ReturnType<typeof stub>) => f.mock.calls.filter(([, i]) => (i as RequestInit | undefined)?.method);

  /** Onay sonrası /akis-sayfa `sonra` verisini döndürür. */
  const onayliStub = (sonra: typeof SAYFA) => {
    let onay = false;
    return stub((url, init) => {
      if (init?.method === 'POST') { onay = true; return { govde: {} }; }
      return { govde: onay ? sonra : SAYFA };
    });
  };

  it('onaydan sonra veri gelmeden başka adıma geçen kullanıcı yerinden oynatılmaz', async () => {
    await zamanli(async () => {
      onayliStub(ILERI);
      render(<AkisSayfaGorunumu slug="f" />);
      await menu();
      await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
      await git('Senaryo');
      await ilerle();
      expect(baslik()).toHaveTextContent('Senaryo');
      expect(mesaj()).toBeNull();
    });
  });

  it('eylemden önce başlayan istek eylemi tüketmez ve ilerletmez; eylem sonrası veri ilerletir', async () => {
    await zamanli(async () => {
      onayliStub(ILERI);
      const gercek = globalThis.fetch;
      let birak: () => void = () => {};
      let tut = false;
      vi.stubGlobal('fetch', async (u: string | URL, i?: RequestInit) => {
        if (tut && String(u).endsWith('/akis-sayfa')) { tut = false; await new Promise<void>((r) => { birak = r; }); }
        return gercek(u, i);
      });
      render(<AkisSayfaGorunumu slug="f" />);
      await menu();
      await ilerle();
      tut = true;
      await act(async () => { window.dispatchEvent(new Event('focus')); });
      await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
      await act(async () => { birak(); });
      expect(baslik()).toHaveTextContent('Ton ve stil');
      expect(mesaj()).toBeNull();
      await ilerle();
      expect(await screen.findByText('Sıradaki adıma geçildi: Sahneler')).toBeInTheDocument();
    });
  });

  it('gömülü formdan kayıt, seçili adım şimdi iken sıradaki adıma geçirir', async () => {
    await zamanli(async () => {
      let kayit = false;
      const ilk = yap(SAYFA, 'temel', { temel: { durum: 'bekleniyor' }, gorsel_kurallar: { durum: 'sirada' } });
      const sonra = yap(SAYFA, 'anlatim', { temel: { durum: 'yapildi' } });
      stub((url, init) => {
        if (init?.method === 'PUT') { kayit = true; return { govde: { brief: { brief_gate_error: '', h3_gate_error: '' }, state: { aspect: '16:9' } } }; }
        return { govde: kayit ? sonra : ilk };
      });
      const onSaved = vi.fn();
      const { container } = render(<AkisSayfaGorunumu slug="f" onSaved={onSaved} />);
      await menu();
      await userEvent.type(await screen.findByRole('textbox', { name: /^Amaç(\s*zorunlu)?$/ }), 'x');
      container.querySelector<HTMLButtonElement>('[data-ornek="brief"] [data-testid="gomulu-kaydet"]')!.click();
      await waitFor(() => expect(onSaved).toHaveBeenCalled());
      await ilerle();
      expect(await screen.findByText('Sıradaki adıma geçildi: Anlatım')).toBeInTheDocument();
      expect(baslik()).toHaveTextContent('Anlatım');
    });
  });

  it('kilit açma sonrası seçili adım şimdi değilse seçim yerinde kalır ve ileti çıkmaz', async () => {
    await zamanli(async () => {
      stub((_u, init) => ({ govde: init?.method === 'PUT' ? ILERI : SAYFA }));
      render(<AkisSayfaGorunumu slug="f" />);
      await git('Senaryo');
      await userEvent.click(screen.getByRole('button', { name: 'Kilidi aç' }));
      await userEvent.type(screen.getByLabelText(/Kilidi açma gerekçesi/), 'deneme');
      await userEvent.click(screen.getByRole('button', { name: 'Gerekçeyle aç' }));
      await ilerle();
      expect(baslik()).toHaveTextContent('Senaryo');
      expect(mesaj()).toBeNull();
    });
  });

  it('yeni şimdi sert kapı adımıysa yalnız seçilir; onay ve kilit isteği yapılmaz', async () => {
    await zamanli(async () => {
      const KAPI = yap(SAYFA, 'kapilar', { gorsel_kurallar: { durum: 'yapildi' } });
      const f = onayliStub(KAPI);
      render(<AkisSayfaGorunumu slug="f" />);
      await menu();
      await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
      await ilerle();
      expect(await screen.findByText('Sıradaki adıma geçildi: Kapılar')).toBeInTheDocument();
      const yazanlar = postlar(f).map(([u, i]) => `${(i as RequestInit).method} ${String(u)}`);
      expect(yazanlar).toEqual(['POST /api/projects/f/akis/onay']);
    });
  });

  it('eylem beklerken slug değişirse eski filmin verisi yeni filmi ilerletmez', async () => {
    await zamanli(async () => {
      let onay = false;
      stub((url, init) => {
        if (init?.method === 'POST') { onay = true; return { govde: {} }; }
        return { govde: onay && url.includes('/projects/f/') ? ILERI : SAYFA };
      });
      const { rerender } = render(<AkisSayfaGorunumu slug="f" />);
      await menu();
      await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
      rerender(<AkisSayfaGorunumu slug="g" />);
      await ilerle(11000);
      await menu();
      expect(baslik()).toHaveTextContent('Ton ve stil');
      expect(mesaj()).toBeNull();
    });
  });
});

describe('GPU meşgul (409) bandı', () => {
  const MESGUL = "Yerel AI/GPU motoru meşgul: Kadro önizleme: amat-7 (24 sn). Otomatik yeniden denenmez; iş bitince aynı düğmeye tekrar basın. Kimin başlattığını ve kuyruğu 'Arka plan işleri' penceresinde görebilirsiniz.";
  const akisGet = (f: ReturnType<typeof stub>) => f.mock.calls.filter(([u, i]) => String(u).endsWith('/akis-sayfa') && !(i as RequestInit | undefined)?.method).length;

  it('onay 409 alırsa bant görünür, otomatik yeniden deneme olmaz, Yenile tam bir çekim yapar', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const f = stub((_u, init) => (init?.method === 'POST' ? { ok: false, status: 409, govde: { detail: MESGUL } } : { govde: SAYFA }));
      render(<AkisSayfaGorunumu slug="f" />);
      await menu();
      await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
      const bant = await screen.findByRole('status', { name: 'GPU meşgul' });
      expect(bant).toHaveTextContent('GPU meşgul: Kadro önizleme: amat-7, 24 sn.');
      expect(screen.queryByText(/Otomatik yeniden denenmez/)).toBeNull();
      const toplam = f.mock.calls.length;
      await act(async () => { await vi.advanceTimersByTimeAsync(30000); });
      expect(f.mock.calls.length).toBe(toplam);
      const once = akisGet(f);
      await userEvent.click(screen.getByRole('button', { name: 'Yenile' }));
      await act(async () => { await vi.advanceTimersByTimeAsync(6000); });
      expect(akisGet(f)).toBe(once + 1);
    } finally {
      vi.useRealTimers();
    }
  });
});

describe('Akış tek sayfa rotası', () => {
  const ws = (stage: string) => render(<FilmWorkspace slug="f" stage={stage} onStage={vi.fn()} telemetry={null}
    notify={vi.fn()} onJobsChanged={vi.fn()} onProjectsChanged={vi.fn()} />);

  it('#/film/f/akis2 yeni sayfayı açar', async () => {
    expect(parseHash('#/film/f/akis2')).toEqual({ page: 'film', slug: 'f', stage: 'akis2' });
    stub();
    ws('akis2');
    expect(await menu()).toBeInTheDocument();
    expect(screen.queryByRole('tablist', { name: 'Film adımları' })).toBeNull();
    expect(screen.queryByText(/Bu adim icin ekran yok/)).toBeNull();
  });

  it('eski #/film/f/akis da akış sayfasını açar ve adresi geçmişe eklemeden akis2 yapar', async () => {
    stub();
    const onStage = vi.fn();
    render(<FilmWorkspace slug="f" stage="akis" onStage={onStage} telemetry={null}
      notify={vi.fn()} onJobsChanged={vi.fn()} onProjectsChanged={vi.fn()} />);
    expect(await menu()).toBeInTheDocument();
    expect(screen.queryByRole('tablist', { name: 'Film adımları' })).toBeNull();
    await waitFor(() => expect(onStage).toHaveBeenCalledWith('akis2', true));
    expect(onStage).toHaveBeenCalledTimes(1);
  });

  it('akis2 açılışında adres yazılmaz, görünüm tercihi okunmaz/yazılmaz', async () => {
    window.localStorage.clear();
    stub();
    const onStage = vi.fn();
    render(<FilmWorkspace slug="f" stage="akis2" onStage={onStage} telemetry={null}
      notify={vi.fn()} onJobsChanged={vi.fn()} onProjectsChanged={vi.fn()} />);
    await menu();
    expect(onStage).not.toHaveBeenCalled();
    expect(window.localStorage.getItem('filmfactory.akisGorunum')).toBeNull();
  });
});

describe('Canlı yenileme ve "Durum değişti" şeridi', () => {
  const DEGISIK = {
    ...SAYFA, simdi: 'sahneler',
    adimlar: SAYFA.adimlar.map((a) => (a.id === 'gorsel_kurallar' || a.id === 'sahneler' || a.id === 'senaryo' ? { ...a, durum: 'yapildi' } : a)),
  };
  const zamanli = async (govde: () => Promise<void>) => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try { await govde(); } finally { vi.useRealTimers(); }
  };
  const ilerle = (ms = 5100) => act(async () => { await vi.advanceTimersByTimeAsync(ms); });
  const okumalar = (f: ReturnType<typeof stub>) => f.mock.calls.filter(([u, i]) => String(u).endsWith('/akis-sayfa') && !(i as RequestInit | undefined)?.method).length;
  // 2 Senaryo & Look: SAYFA'da eskimiş (sahneler eskimiş), DEGISIK'te tüm altları yapıldı → "onaylı" (beş durum).
  const tonStil = async () => within(await menu()).getByRole('button', { name: /^2 Senaryo & Look/ });
  const serit = () => screen.queryByTestId('akis-durum-degisti');
  /** Sunucu durumu değiştirilebilir; /akis-sayfa okumaları `durum.sayfa`yı döndürür. */
  const degisenStub = () => {
    const durum = { sayfa: SAYFA as typeof SAYFA };
    const f = stub((_u, init) => (init?.method === 'PUT' ? (durum.sayfa = DEGISIK, { govde: DEGISIK }) : { govde: durum.sayfa }));
    return { f, durum };
  };
  /** Sahneler (brief) adımını seçip Amaç alanına yazar: form kirli olur. */
  const kirlet = async () => {
    await git('Sahneler');
    const alan = await screen.findByRole('textbox', { name: /^Amaç(\s*zorunlu)?$/ });
    await userEvent.type(alan, 'x');
    return alan as HTMLInputElement;
  };

  it('durumImzasi adım durumları ve şimdiyi kapsar', () => {
    expect(durumImzasi(SAYFA as never)).toBe(durumImzasi({ ...SAYFA, toplam: 99 } as never));
    expect(durumImzasi(SAYFA as never)).not.toBe(durumImzasi(DEGISIK as never));
    expect(durumImzasi(SAYFA as never)).not.toBe(durumImzasi({ ...SAYFA, simdi: 'temel' } as never));
    const ozetKilit = { ...SAYFA, adimlar: SAYFA.adimlar.map((x) => ({ ...x, ozet: 'yeni özet', kilit: 'acik' })) };
    expect(durumImzasi(ozetKilit as never)).toBe(durumImzasi(SAYFA as never));
  });

  it('iş bitince (isCalisiyor true → false) bir kez daha okur ve yeni durumu gösterir', async () => {
    await zamanli(async () => {
      const { f, durum } = degisenStub();
      const { rerender } = render(<AkisSayfaGorunumu slug="f" isCalisiyor />);
      await menu();
      await ilerle();
      expect(okumalar(f)).toBe(2);
      durum.sayfa = DEGISIK;
      rerender(<AkisSayfaGorunumu slug="f" isCalisiyor={false} />);
      await ilerle();
      expect(okumalar(f)).toBe(3);
      await waitFor(async () => expect(await tonStil()).toHaveClass('s13-onayli'));
      await ilerle(20000);
      expect(okumalar(f)).toBe(3);
    });
  });

  it('iş bitince form kirliyse şerit çıkar, menü eski kalır', async () => {
    await zamanli(async () => {
      const { durum } = degisenStub();
      const { rerender } = render(<AkisSayfaGorunumu slug="f" isCalisiyor />);
      await kirlet();
      durum.sayfa = DEGISIK;
      rerender(<AkisSayfaGorunumu slug="f" isCalisiyor={false} />);
      await ilerle();
      expect(await screen.findByTestId('akis-durum-degisti')).toBeInTheDocument();
      expect(await tonStil()).toHaveClass('s13-eskimis');
    });
  });

  it('refreshTick değişince okur; ilk çizimde fazladan okuma yok', async () => {
    await zamanli(async () => {
      const f = stub();
      const { rerender } = render(<AkisSayfaGorunumu slug="f" refreshTick={0} />);
      await menu();
      await ilerle(10000);
      expect(okumalar(f)).toBe(1);
      rerender(<AkisSayfaGorunumu slug="f" refreshTick={1} />);
      await ilerle();
      expect(okumalar(f)).toBe(2);
    });
  });

  it('kilit PUT beklerken film değişirse eski filmin sayfası yeni filme uygulanmaz', async () => {
    await zamanli(async () => {
      const G = { ...SAYFA, adimlar: SAYFA.adimlar.map((x) => (x.id === 'temel' ? { ...x, ad: 'G temeli' } : x)) };
      stub((u, init) => (init?.method === 'PUT' ? { govde: DEGISIK } : { govde: u.includes('/projects/g/') ? G : SAYFA }));
      const gercek = globalThis.fetch;
      let birak: () => void = () => {};
      vi.stubGlobal('fetch', async (u: string | URL, i?: RequestInit) => {
        if (i?.method === 'PUT' && String(u).endsWith('/akis-kilit')) await new Promise<void>((r) => { birak = r; });
        return gercek(u, i);
      });
      const { rerender } = render(<AkisSayfaGorunumu slug="f" />);
      await git('Senaryo');
      await userEvent.click(screen.getByRole('button', { name: 'Kilidi aç' }));
      await userEvent.type(screen.getByLabelText(/Kilidi açma gerekçesi/), 'deneme');
      await userEvent.click(screen.getByRole('button', { name: 'Gerekçeyle aç' }));
      rerender(<AkisSayfaGorunumu slug="g" />);
      await adimaGit(/^1 Başlangıç/);
      expect(screen.getByRole('tab', { name: 'G temeli' })).toBeInTheDocument();
      await act(async () => { birak(); });
      await ilerle();
      expect(screen.getByRole('tab', { name: 'G temeli' })).toBeInTheDocument();
      expect(await tonStil()).toHaveClass('s13-eskimis');
    });
  });

  it('isCalisiyor true iken 5 sn\'de yeniden okur; false iken okumaz', async () => {
    await zamanli(async () => {
      const f = stub();
      const { rerender } = render(<AkisSayfaGorunumu slug="f" isCalisiyor={false} />);
      await menu();
      await ilerle(20000);
      expect(okumalar(f)).toBe(1);
      rerender(<AkisSayfaGorunumu slug="f" isCalisiyor />);
      await ilerle();
      expect(okumalar(f)).toBe(2);
    });
  });

  it('form kirliyken farklı durum gelirse şerit çıkar, menü eski kalır, yazı korunur; "Yenile" uygular', async () => {
    await zamanli(async () => {
      const { durum } = degisenStub();
      render(<AkisSayfaGorunumu slug="f" isCalisiyor />);
      const alan = await kirlet();
      durum.sayfa = DEGISIK;
      await ilerle();
      const s = await screen.findByTestId('akis-durum-degisti');
      expect(s).toHaveAttribute('role', 'status');
      expect(s).toHaveTextContent('Durum değişti.');
      expect(await tonStil()).toHaveClass('s13-eskimis');
      expect(alan.value).toMatch(/x$/);
      await userEvent.click(within(s).getByRole('button', { name: 'Yenile' }));
      expect(serit()).toBeNull();
      expect(await tonStil()).toHaveClass('s13-onayli');
      expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Sinopsis');
      expect(alan.value).toMatch(/x$/);
    });
  });

  it('form kirliyken aynı durum gelirse şerit çıkmaz', async () => {
    await zamanli(async () => {
      const { durum } = degisenStub();
      render(<AkisSayfaGorunumu slug="f" isCalisiyor />);
      await kirlet();
      durum.sayfa = { ...SAYFA, adimlar: SAYFA.adimlar.map((a) => ({ ...a })) };
      await ilerle();
      expect(serit()).toBeNull();
    });
  });

  it('form temizken yeni durum doğrudan uygulanır', async () => {
    await zamanli(async () => {
      const { durum } = degisenStub();
      render(<AkisSayfaGorunumu slug="f" isCalisiyor />);
      await menu();
      durum.sayfa = DEGISIK;
      await ilerle();
      await waitFor(async () => expect(await tonStil()).toHaveClass('s13-onayli'));
      expect(serit()).toBeNull();
    });
  });

  it('form temizlenince bekletilen durum kendiliğinden uygulanır', async () => {
    await zamanli(async () => {
      const { durum } = degisenStub();
      render(<AkisSayfaGorunumu slug="f" isCalisiyor />);
      const alan = await kirlet();
      durum.sayfa = DEGISIK;
      await ilerle();
      expect(await screen.findByTestId('akis-durum-degisti')).toBeInTheDocument();
      await userEvent.type(alan, '{Backspace}');
      await waitFor(() => expect(serit()).toBeNull());
      expect(await tonStil()).toHaveClass('s13-onayli');
    });
  });

  it('kullanıcının kendi eyleminin sonucu form kirliyken de uygulanır', async () => {
    await zamanli(async () => {
      degisenStub();
      render(<AkisSayfaGorunumu slug="f" />);
      await kirlet();
      await git('Senaryo');
      await userEvent.click(screen.getByRole('button', { name: 'Kilidi aç' }));
      await userEvent.type(screen.getByLabelText(/Kilidi açma gerekçesi/), 'deneme');
      await userEvent.click(screen.getByRole('button', { name: 'Gerekçeyle aç' }));
      await waitFor(async () => expect(await tonStil()).toHaveClass('s13-onayli'));
      expect(serit()).toBeNull();
      await ilerle();
      expect(serit()).toBeNull();
      expect(await tonStil()).toHaveClass('s13-onayli');
    });
  });

  it('FilmWorkspace: GPU meşgulken akis2 sayfası 5 sn\'de yeniden okur', async () => {
    await zamanli(async () => {
      const f = stub();
      const gpu = { busy: true, external_sd_cli_running: false, external_process: null, active_job_id: 'j1', active_job_label: 'Çekim', elapsed_s: 3 };
      render(<FilmWorkspace slug="f" stage="akis2" onStage={vi.fn()} telemetry={{ gpu } as never}
        notify={vi.fn()} onJobsChanged={vi.fn()} onProjectsChanged={vi.fn()} />);
      await menu();
      expect(okumalar(f)).toBe(1);
      await ilerle();
      expect(okumalar(f)).toBe(2);
    });
  });
});

describe('Son inceleme dalgası', () => {
  const wsProps = { onStage: vi.fn(), telemetry: null, notify: vi.fn(), onJobsChanged: vi.fn() };
  const briefOkumalari = (f: ReturnType<typeof stub>) => f.mock.calls.filter(([u, i]) => String(u).endsWith('/brief') && !(i as RequestInit | undefined)?.method).length;

  it('FilmWorkspace akis2: OnayKutusu onayı sonrası gömülü BriefView yeniden yüklenir ve projeler güncellenir', async () => {
    const f = stub();
    const onProjectsChanged = vi.fn();
    render(<FilmWorkspace slug="f" stage="akis2" {...wsProps} onProjectsChanged={onProjectsChanged} />);
    await menu();
    await waitFor(() => expect(briefOkumalari(f)).toBeGreaterThan(0));
    const once = briefOkumalari(f);
    await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
    await waitFor(() => expect(onProjectsChanged).toHaveBeenCalled());
    await waitFor(() => expect(briefOkumalari(f)).toBeGreaterThan(once));
  });

  it('gömülü formdan kayıt tam bir kez /akis-kilit/temizle çağırır', async () => {
    const temelSimdi = { ...SAYFA, simdi: 'temel', adimlar: SAYFA.adimlar.map((a) => (a.id === 'temel' ? { ...a, durum: 'bekleniyor' } : a)) };
    const f = stub((_url, init) => (init?.method === 'PUT'
      ? { govde: { brief: { brief_gate_error: '', h3_gate_error: '' }, state: { aspect: '16:9' } } }
      : { govde: temelSimdi }));
    const { container } = render(<AkisSayfaGorunumu slug="f" />);
    await menu();
    await userEvent.type(await screen.findByRole('textbox', { name: /^Amaç(\s*zorunlu)?$/ }), 'x');
    container.querySelector<HTMLButtonElement>('[data-ornek="brief"] [data-testid="gomulu-kaydet"]')!.click();
    await waitFor(() => expect(f.mock.calls.filter(([u]) => String(u).endsWith('/akis-kilit/temizle')).length).toBe(1));
    expect(f.mock.calls.filter(([u, i]) => String(u).endsWith('/akis-kilit/temizle') && (i as RequestInit).method === 'POST')).toHaveLength(1);
  });

  describe('Temel bilgilerde "Devam →" önce kaydeder', () => {
    const temelYapildi = { ...SAYFA, adimlar: SAYFA.adimlar.map((a) => (a.id === 'temel' ? { ...a, hedef: { sekme: 'brief', alt: 'temel' } } : a)) };
    const briefYazimlari = (f: ReturnType<typeof stub>) => f.mock.calls.filter(([u, i]) => String(u).endsWith('/brief') && (i as RequestInit | undefined)?.method === 'PUT');
    const devam = () => within(screen.getByTestId('akis-adim-eylemi')).getByRole('button', { name: 'Devam → 2 Senaryo & Look' });

    it('değişiklik yokken "Brief\'i kaydet" görünmez ve Devam hiçbir şey yazmadan geçer', async () => {
      const f = stub(() => ({ govde: temelYapildi }));
      const { container } = render(<AkisSayfaGorunumu slug="f" adres="temel" />);
      await screen.findByRole('textbox', { name: /^Amaç(\s*zorunlu)?$/ });
      expect(container.querySelector('[data-ornek="brief"] [data-testid="gomulu-kaydet"]')).toBeNull();
      await userEvent.click(devam());
      await waitFor(() => expect(seciliAdim()).toMatch(/^2 Senaryo/));
      expect(briefYazimlari(f)).toHaveLength(0);
    });

    it('değişiklik varken Devam önce PUT brief yazar, sonra 2 Senaryo açılır', async () => {
      const sira: string[] = [];
      const f = stub((url, init) => {
        if (init?.method === 'PUT' && url.endsWith('/brief')) { sira.push('PUT brief'); return { govde: { brief: { brief_gate_error: '', h3_gate_error: '' }, state: { aspect: '16:9' } } }; }
        return { govde: temelYapildi };
      });
      const { container } = render(<AkisSayfaGorunumu slug="f" adres="temel" />);
      await userEvent.type(await screen.findByRole('textbox', { name: /^Amaç(\s*zorunlu)?$/ }), 'x');
      expect(container.querySelector('[data-ornek="brief"] [data-testid="gomulu-kaydet"]')).not.toBeNull();
      await userEvent.click(devam());
      await waitFor(() => expect(seciliAdim()).toMatch(/^2 Senaryo/));
      expect(briefYazimlari(f)).toHaveLength(1);
      expect(sira).toEqual(['PUT brief']);
    });

    it('kayıt başarısızsa Brief\'te kalınır, değişiklik ve kayıt düğmesi durur', async () => {
      stub((url, init) => (init?.method === 'PUT' && url.endsWith('/brief') ? { ok: false, status: 500, govde: { detail: 'disk dolu' } } : { govde: temelYapildi }));
      const { container } = render(<AkisSayfaGorunumu slug="f" adres="temel" />);
      await userEvent.type(await screen.findByRole('textbox', { name: /^Amaç(\s*zorunlu)?$/ }), 'x');
      await userEvent.click(devam());
      await waitFor(() => expect(devam()).toBeEnabled());
      expect(seciliAdim()).toMatch(/^1 Başlangıç/);
      expect(container.querySelector('[data-ornek="brief"] [data-testid="gomulu-kaydet"]')).not.toBeNull();
    });
  });

  it('film değişince önceki filmin adımları yeni slug altında hiç çizilmez', async () => {
    const f = stub();
    const props = { ...wsProps, onProjectsChanged: vi.fn() };
    const { rerender } = render(<FilmWorkspace slug="f" stage="akis2" {...props} />);
    await menu();
    const ikincisi = vi.fn(async (input: string | URL, init?: RequestInit) => (
      String(input).includes('/projects/g/akis-sayfa') ? new Promise<Response>(() => undefined) : f(input, init)));
    vi.stubGlobal('fetch', ikincisi);
    rerender(<FilmWorkspace slug="g" stage="akis2" {...props} />);
    expect(screen.queryByRole('navigation', { name: 'Üretim adımları' })).toBeNull();
    expect(screen.getByRole('status')).toHaveTextContent('Akış yükleniyor');
  });
});

describe('Üretim ekranları menüsü kalktı; "<ad> →" düğmesi', () => {
  const HEPSI = { ...SAYFA, simdi: null, yapilan: 8, adimlar: SAYFA.adimlar.map((a) => ({ ...a, durum: 'yapildi', onay: false })) };

  it('üst çubukta "Üretim ekranları" menüsü ve "Eski görünüm" bağlantısı yok', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" />);
    await menu();
    expect(screen.queryByRole('button', { name: 'Üretim ekranları' })).toBeNull();
    expect(screen.queryByRole('link', { name: 'Eski görünüm' })).toBeNull();
  });

  it('simdi null iken kapı/hazırlık adımında alt eylemde "<ad> →" ana düğmesi çıkar (Devam ayrı); tıklanınca üretim adımı seçilir, adres değişmez', async () => {
    stub(() => ({ govde: HEPSI }));
    window.location.hash = '#/film/f/akis2';
    render(<AkisSayfaGorunumu slug="f" />);
    const nav = await menu();
    await git('Kapılar');
    const cubuk = screen.getByTestId('akis-adim-eylemi');
    const ana = within(cubuk).getByRole('button', { name: 'Niyet ve storyboard →' });
    // Tek birincil düğme: Devam; sunucunun önerdiği ekran ikincil (iki birincil düğme yok).
    expect(ana).not.toHaveClass('akis-dugme-ana');
    expect(cubuk.querySelectorAll('.akis-dugme-ana')).toHaveLength(1);
    expect(within(cubuk).getByRole('button', { name: 'Devam → 6 Çekim' })).toHaveClass('akis-dugme-ana');
    expect(within(cubuk).getByRole('button', { name: 'Devam → 6 Çekim' })).toBeEnabled();
    expect(screen.queryByRole('button', { name: /İleri/ })).toBeNull();
    await userEvent.click(ana);
    expect(within(nav).getByRole('button', { name: /^4 Storyboard/ })).toHaveAttribute('aria-current', 'step');
    expect(window.location.hash).toBe('#/film/f/akis2');
    expect(await screen.findByTestId('arac-StoryboardView')).toBeInTheDocument();
    window.location.hash = '';
  });

  it('"<ad> →" düğmesi hedef adım listede yoksa çıkmaz', async () => {
    stub(() => ({ govde: { ...HEPSI, sonraki_ekran: { sekme: 'yok-boyle-sekme', ad: 'Olmayan ekran' } } }));
    render(<AkisSayfaGorunumu slug="f" />);
    await git('Kapılar');
    expect(screen.queryByRole('button', { name: /Olmayan ekran →/ })).toBeNull();
  });

  it('menüde gezinmek POST göndermez', async () => {
    const f = stub();
    render(<AkisSayfaGorunumu slug="f" />);
    const nav = await menu();
    const once = f.mock.calls.length;
    await git('Lisans');
    expect(f.mock.calls.slice(once).filter(([, i]) => (i as RequestInit | undefined)?.method === 'POST')).toHaveLength(0);
  });
});

describe('Üretim adımları tek sayfada', () => {
  const HEPSI = { ...SAYFA, simdi: null, yapilan: 8, adimlar: SAYFA.adimlar.map((a) => ({ ...a, durum: 'yapildi', onay: false })) };
  const URETIM = ['Niyet & Storyboard', 'Animatik', 'Ses & Miks', 'Çekim', 'Dailies', 'Kurgu', 'Skor', '4K Master', 'Lisans'];
  const evreler = (durumlar: Record<string, string>) => ['storyboard', 'besteci', 'ses', 'cekim', 'dailies', 'kurgu', 'master', 'lisans']
    .map((id, index) => ({ id, index, name: id, status: durumlar[id] ?? 'BEKLIYOR', meta: `${id} meta` }));
  const seciliAd = async () => within(await menu()).getAllByRole('button').find((d) => d.getAttribute('aria-current') === 'step');
  const degistirenler = (f: ReturnType<typeof stub>) => f.mock.calls.filter(([, i]) => {
    const m = (i as RequestInit | undefined)?.method;
    return m === 'POST' || m === 'PUT' || m === 'DELETE';
  });

  it('üretim adımı seçmek hiçbir POST/PUT/DELETE göndermez ve ilgili ekranı gösterir', async () => {
    const f = stub();
    render(<AkisSayfaGorunumu slug="f" />);
    const nav = await menu();
    const once = f.mock.calls.length;
    expect(nav).toBeInTheDocument();
    for (const ad of URETIM) await git(ad);
    expect(await screen.findByTestId('arac-MasterTeslimView')).toBeInTheDocument();
    expect(degistirenler({ mock: { calls: f.mock.calls.slice(once) } } as never)).toHaveLength(0);
  });

  it('üretim adımında onay kutusu, kilit ve durum şeridi yok; başlık "adım n/12"', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" />);
    await git('Kurgu');
    expect(await screen.findByTestId('arac-KurguView')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Onayla' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Kilidi aç' })).toBeNull();
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('8 Kurgu');
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('adım 8/12');
  });

  it('hazırlık formuna yazılan kaydedilmemiş metin üretim adımına gidip dönünce korunur', async () => {
    const temelSimdi = { ...SAYFA, simdi: 'temel', adimlar: SAYFA.adimlar.map((a) => (a.id === 'temel' ? { ...a, durum: 'bekleniyor' } : a)) };
    stub(() => ({ govde: temelSimdi }));
    render(<AkisSayfaGorunumu slug="f" />);
    await menu();
    const amac = await screen.findByRole('textbox', { name: /^Amaç(\s*zorunlu)?$/ });
    await userEvent.clear(amac);
    await userEvent.type(amac, 'yarımKalanMetin');
    await git('Niyet & Storyboard');
    expect(await screen.findByTestId('arac-StoryboardView')).toBeInTheDocument();
    expect(screen.queryByRole('textbox', { name: /^Amaç(\s*zorunlu)?$/ })).toBeNull();
    await git('Temel bilgiler');
    expect(screen.queryByTestId('arac-StoryboardView')).toBeNull();
    expect(screen.getByRole('textbox', { name: /^Amaç(\s*zorunlu)?$/ })).toHaveValue('yarımKalanMetin');
  });

  it('KİLİT 1\'den Devam 6 Çekim\'e geçer; oradan Geri KİLİT 1\'e döner; Animatik\'ten Devam KİLİT 1 (12 sırası)', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" />);
    await git('Kapılar');
    expect(screen.queryByTestId('akis-aksiyon')).toBeNull();
    await userEvent.click(within(screen.getByTestId('akis-adim-eylemi')).getByRole('button', { name: 'Devam → 6 Çekim' }));
    expect(await seciliAd()).toHaveAccessibleName(/^6 Çekim/);
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('adım 6/12');
    expect(await screen.findByTestId('arac-CekimKuyrukView')).toBeInTheDocument();
    const eylem = screen.getByTestId('akis-adim-eylemi');
    expect(within(eylem).getByRole('button', { name: 'Devam → 7 Dailies' })).toBeEnabled();
    expect(within(eylem).getByRole('button', { name: 'Şimdiki adıma dön: Ton ve stil' })).toBeInTheDocument();
    await userEvent.click(within(eylem).getByRole('button', { name: '← Geri: KİLİT 1' }));
    expect(await seciliAd()).toHaveAccessibleName(/^K1 Ön prodüksiyon onayı/);
    await git('Animatik');
    expect(within(await screen.findByTestId('akis-adim-eylemi')).getByRole('button', { name: 'Devam → KİLİT 1' })).toBeEnabled();
    // Ses & Miks'te "Devam → 6 Çekim" çelişkisi yok: sıra 12 adımın sırasıdır.
    await git('Ses & Miks');
    expect(within(await screen.findByTestId('akis-adim-eylemi')).getByRole('button', { name: 'Devam → 11 Master' })).toBeEnabled();
    expect(screen.queryByRole('button', { name: /Devam → 6 Çekim/ })).toBeNull();
  });

  it('rehber bitmiş, gui_stages storyboard "sıradaki": ilk seçim uretim:storyboard', async () => {
    stub(() => ({ govde: HEPSI }));
    render(<AkisSayfaGorunumu slug="f" projectState={{ gui_stages: evreler({ storyboard: 'SIRADAKI' }) } as never} />);
    expect(await seciliAd()).toHaveAccessibleName(/^4 Storyboard/);
    expect(await screen.findByTestId('arac-StoryboardView')).toBeInTheDocument();
  });

  it('rehber bitmiş, storyboard tamam ve müzik sıradaki: ilk seçim 9 Skor (besteci kuralı)', async () => {
    stub(() => ({ govde: HEPSI }));
    render(<AkisSayfaGorunumu slug="f" projectState={{ gui_stages: evreler({ storyboard: 'TAMAM', besteci: 'SIRADAKI' }) } as never} />);
    expect(await seciliAd()).toHaveAccessibleName(/^9 Skor/);
    expect(await screen.findByTestId('arac-BesteciView')).toBeInTheDocument();
  });

  it('rehber bitmemişse gui_stages ne derse desin ilk seçim şimdiki hazırlık adımıdır', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" projectState={{ gui_stages: evreler({ storyboard: 'SIRADAKI' }) } as never} />);
    expect(await seciliAd()).toHaveAccessibleName(/^2 Senaryo & Look/);
  });

  it('arka plan yenilemesi seçili üretim adımını değiştirmez', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      let n = 0;
      const ILERI = { ...SAYFA, simdi: 'sahneler', adimlar: SAYFA.adimlar.map((a) => (a.id === 'gorsel_kurallar' ? { ...a, durum: 'yapildi' } : a)) };
      stub(() => ({ govde: n++ === 0 ? SAYFA : (n % 2 ? ILERI : HEPSI) }));
      render(<AkisSayfaGorunumu slug="f" isCalisiyor />);
      await git('Kurgu');
      await act(async () => { window.dispatchEvent(new Event('focus')); await vi.advanceTimersByTimeAsync(5100); });
      await act(async () => { await vi.advanceTimersByTimeAsync(5100); });
      expect(n).toBeGreaterThan(2);
      expect(await seciliAd()).toHaveAccessibleName(/^8 Kurgu/);
      expect(screen.getByTestId('arac-KurguView')).toBeInTheDocument();
      expect(screen.queryByTestId('akis-yonlendirme')).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it('Çekim adımı üç kolonda; tek alt eylem kabuktadır, eski alt çubuk çizilmez; Geri bir önceki adıma gider', async () => {
    const f = stub();
    render(<AkisSayfaGorunumu slug="f" />);
    await git('Çekim');
    expect(await screen.findByRole('region', { name: 'Çekim: bu adımın işi' })).toBeInTheDocument();
    expect(screen.queryByTestId('akis-aksiyon')).toBeNull();
    const eylem = screen.getByTestId('akis-adim-eylemi');
    expect(within(eylem).getByRole('button', { name: 'Devam → 7 Dailies' })).toBeEnabled();
    expect(degistirenler(f)).toHaveLength(0);
    await userEvent.click(within(eylem).getByRole('button', { name: '← Geri: KİLİT 1' }));
    expect(await seciliAd()).toHaveAccessibleName(/^K1 /);
    expect(await screen.findByRole('region', { name: 'Ön prodüksiyon onayı: bu adımın işi' })).toBeInTheDocument();
    expect(screen.queryByTestId('akis-aksiyon')).toBeNull();
    await git('Dailies');
    await userEvent.click(within(screen.getByTestId('akis-adim-eylemi')).getByRole('button', { name: '← Geri: 6 Çekim' }));
    expect(await screen.findByRole('region', { name: 'Çekim: bu adımın işi' })).toBeInTheDocument();
  });

  it('plan çekmecesi Çekim sol kolonundan açılır: yerel modal, Esc odağı geri verir, "Çekim\'de seç" seçimi yazar ve iş başlatmaz', async () => {
    const { showModal } = dialogSahtesiKur();
    const sb = { shots: [{ id: 'sc01_sh01', keyframe: null, engine: 'h3' }, { id: 'sc01_sh02', keyframe: 'k.png', engine: 'h3' }] };
    const f = stub((url) => ({ govde: url.endsWith('/storyboard') ? sb : url.endsWith('/dailies') ? { groups: [] } : SAYFA }));
    const { container } = render(<AkisSayfaGorunumu slug="f" />);
    await git('Çekim');
    const sol = await screen.findByRole('complementary', { name: 'Önceki adımdan gelen' });
    await yanAc(sol);
    const ac = await within(sol).findByRole('button', { name: 'Çekmecede aç: sc01_sh01' });
    await userEvent.click(ac);
    const d = await screen.findByRole('dialog', { name: /Plan sc01_sh01/ });
    expect(showModal).toHaveBeenCalledTimes(1);
    expect(container.querySelector('.akis-sayfa')).not.toHaveAttribute('inert');
    await userEvent.keyboard('{ArrowRight}');
    expect(within(d).getByRole('heading', { name: 'Plan sc01_sh02' })).toBeInTheDocument();
    esc(d);
    expect(screen.queryByRole('dialog')).toBeNull();
    await waitFor(() => expect(document.activeElement).toBe(ac));
    aracProplari.CekimKuyrukView = [];
    await userEvent.click(ac);
    await userEvent.click(await screen.findByRole('button', { name: "Çekim'de seç" }));
    await waitFor(() => expect(aracProplari.CekimKuyrukView.at(-1)?.disSecim).toEqual({ planlar: ['sc01_sh01'], n: 1 }));
    expect(degistirenler(f)).toHaveLength(0);
    expect(f.mock.calls.some(([u]) => String(u).includes('/shoot/'))).toBe(false);
  });

  describe('Çekim seçimi ve çekmece yaşam döngüsü', () => {
    const sb = { shots: [{ id: 'sc01_sh01', keyframe: null, engine: 'h3' }, { id: 'sc01_sh02', keyframe: 'k.png', engine: 'h3' }] };
    const govde = (url: string) => ({ govde: url.endsWith('/storyboard') ? sb : url.endsWith('/dailies') ? { groups: [] } : SAYFA });
    const cekmecedenSec = async () => {
      const sol = await screen.findByRole('complementary', { name: 'Önceki adımdan gelen' });
      await yanAc(sol);
      await userEvent.click(await within(sol).findByRole('button', { name: 'Çekmecede aç: sc01_sh01' }));
      await userEvent.click(await screen.findByRole('button', { name: "Çekim'de seç" }));
    };

    it('Çekim\'den çıkıp dönünce eski seçim yeniden yazılmaz; tekrar istek yine "değişti" sayılır', async () => {
      dialogSahtesiKur();
      stub(govde);
      render(<AkisSayfaGorunumu slug="f" />);
      const nav = await menu();
      await git('Çekim');
      await cekmecedenSec();
      await waitFor(() => expect(aracProplari.CekimKuyrukView.at(-1)?.disSecim).toEqual({ planlar: ['sc01_sh01'], n: 1 }));
      await cekmecedenSec();
      await waitFor(() => expect(aracProplari.CekimKuyrukView.at(-1)?.disSecim).toEqual({ planlar: ['sc01_sh01'], n: 2 }));
      await git('Dailies');
      aracProplari.CekimKuyrukView = [];
      await git('Çekim');
      await screen.findByTestId('arac-CekimKuyrukView');
      expect(aracProplari.CekimKuyrukView.at(-1)?.disSecim).toBeUndefined();
    });

    it('adres geri/ileri ile değişince çekmece kapanır, odak body\'ye düşmez', async () => {
      dialogSahtesiKur();
      stub(govde);
      const { rerender } = render(<AkisSayfaGorunumu slug="f" adres="cekim" onAdres={vi.fn()} />);
      // Hazırlık adımları da üç kolonludur: önce Çekim'in açıldığını bekle (ilk karede varsayılan adımın kolonu olabilir).
      const orta = await screen.findByRole('region', { name: 'Çekim: bu adımın işi' });
      const sol = orta.parentElement?.querySelector<HTMLElement>('aside[aria-label="Önceki adımdan gelen"]') as HTMLElement;
      await yanAc(sol);
      await userEvent.click(await within(sol).findByRole('button', { name: 'Çekmecede aç: sc01_sh01' }));
      expect(await screen.findByRole('dialog')).toBeInTheDocument();
      rerender(<AkisSayfaGorunumu slug="f" adres="dailies" onAdres={vi.fn()} />);
      await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
      await waitFor(() => expect(document.activeElement).not.toBe(document.body));
    });

    it.each([['Niyet & Storyboard'], ['Animatik'], ['Skor'], ['Ses & Miks'], ['Dailies'], ['Kurgu'], ['4K Master'], ['Lisans']])(
      '%s adımında plan seçiciden çekmece açılır, hiçbir yazma isteği gitmez', async (ad) => {
        dialogSahtesiKur();
        const f = stub(govde);
        render(<AkisSayfaGorunumu slug="f" />);
        await git(ad);
        await userEvent.selectOptions(await screen.findByRole('combobox', { name: 'Plan aç' }), 'sc01_sh02');
        expect(await screen.findByRole('dialog', { name: /Plan sc01_sh02/ })).toBeInTheDocument();
        expect(degistirenler(f)).toHaveLength(0);
      });

    it('GET sayısı: aynı tazelikte adımlar arası gidip gelmek aynı kaynağı yeniden çekmez; çekmeceden yazım her kaynağı bir kez tazeler', async () => {
      dialogSahtesiKur();
      const dailies = { groups: [{ shot_id: 'sc01_sh01', selected_take: null, takes: [{ take: 't1', karar: '' }] }] };
      const f = stub((url, init) => ({ govde: init?.method === 'PATCH' ? { dailies } : url.endsWith('/dailies') ? dailies : govde(url).govde }));
      const KAYNAK = /\/api\/(projects\/f\/(storyboard|dailies|approvals|pickup|edit|intent|music|audio|master)|queue)$/;
      const sayim = () => f.mock.calls.filter(([u, i]) => KAYNAK.test(String(u)) && !(i as RequestInit | undefined)?.method)
        .reduce<Record<string, number>>((a, [u]) => ({ ...a, [String(u)]: (a[String(u)] ?? 0) + 1 }), {});
      const udOkuma = () => f.mock.calls.filter(([u]) => String(u).endsWith('/uretim-durum')).length;
      render(<AkisSayfaGorunumu slug="f" />);
      await menu();
      await git('Çekim');
      await screen.findByRole('region', { name: 'Çekim: bu adımın işi' });
      await waitFor(() => expect(sayim()['/api/projects/f/intent']).toBe(1));
      // Aynı tazelikte gidip gelmek (Çekim ↔ Kurgu; ikisi de dailies okur) yeniden çekmez. Dailies'ten çıkış ise
      // ham yüklemeler yüzünden filmi bayatlatır (ayrı testte): gidiş-dönüş Dailies üzerinden yapılmaz.
      await git('Kurgu');
      await screen.findByRole('region', { name: 'Kurgu: bu adımın işi' });
      await waitFor(() => expect(sayim()['/api/projects/f/edit']).toBe(1));
      await git('Çekim');
      await screen.findByRole('region', { name: 'Çekim: bu adımın işi' });
      await git('Dailies');
      await waitFor(() => expect(sayim()['/api/queue']).toBe(1));
      const once = sayim();
      expect(Object.values(once).every((n) => n === 1)).toBe(true);
      // uretim-durum sayfa başına bir kez okunur: adımlar arası gezinme yeni GET göndermez.
      expect(udOkuma()).toBe(1);
      const sol = await screen.findByRole('complementary', { name: 'Önceki adımdan gelen' });
      await yanAc(sol);
      await userEvent.click(await within(sol).findByRole('button', { name: 'Çekmecede aç: sc01_sh01' }));
      await waitFor(() => expect(sayim()['/api/projects/f/edit']).toBe(1));
      await new Promise((r) => setTimeout(r, 20));
      const acikken = sayim();
      await userEvent.click(await screen.findByRole('button', { name: 'Yeniden çek' }));
      await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
      await waitFor(() => expect(sayim()['/api/projects/f/dailies']).toBe(2));
      await new Promise((r) => setTimeout(r, 20));
      const sonra = sayim();
      for (const u of Object.keys(acikken)) expect(sonra[u], u).toBe(acikken[u] + 1);
      expect(f.mock.calls.some(([u]) => String(u).includes('/shoot/'))).toBe(false);
    });

    it('ortadaki ekranın yazımı (Dailies oyu) sayfa tikini oynatmasa da Kurgu açılınca dailies yeniden okunur; yazımsız dönüş yeni GET göndermez', async () => {
      const f = stub(govde);
      const okuma = (uc: string) => f.mock.calls.filter(([u, i]) => String(u) === `/api/projects/f/${uc}` && !(i as RequestInit | undefined)?.method).length;
      render(<AkisSayfaGorunumu slug="f" />);
      await menu();
      await git('Çekim');
      await screen.findByRole('region', { name: 'Çekim: bu adımın işi' });
      await waitFor(() => expect(okuma('dailies')).toBe(1));
      await git('Kurgu');
      await screen.findByRole('region', { name: 'Kurgu: bu adımın işi' });
      await git('Çekim');
      await new Promise((r) => setTimeout(r, 20));
      expect(okuma('dailies')).toBe(1);
      // DailiesView'in kendi oyu: apiFetch ile PATCH (ekran kodu değişmez, sayfa tiki değişmez).
      await act(async () => { await apiFetch('/api/projects/f/dailies/t1/vote', { method: 'PATCH', body: JSON.stringify({ karar: 'SECILDI' }) }); });
      await git('Kurgu');
      await screen.findByRole('region', { name: 'Kurgu: bu adımın işi' });
      await waitFor(() => expect(okuma('dailies')).toBe(2));
      await git('Çekim');
      await git('Kurgu');
      await new Promise((r) => setTimeout(r, 20));
      expect(okuma('dailies')).toBe(2);
    });

    it('Dailies\'ten çıkış (ham fetch yüklemeleri dinleyiciden geçmez): yazım olmasa da kolonlar dailies\'i yeniden okur ve uretim-durum bir kez tazelenir', async () => {
      const f = stub(govde);
      const okuma = (uc: string) => f.mock.calls.filter(([u, i]) => String(u) === `/api/projects/f/${uc}` && !(i as RequestInit | undefined)?.method).length;
      render(<AkisSayfaGorunumu slug="f" />);
      await menu();
      await git('Dailies');
      await screen.findByRole('region', { name: 'Dailies: bu adımın işi' });
      await waitFor(() => expect(okuma('dailies')).toBe(1));
      await new Promise((r) => setTimeout(r, 20));
      const ud = okuma('uretim-durum');
      await git('Kurgu');
      await screen.findByRole('region', { name: 'Kurgu: bu adımın işi' });
      await waitFor(() => expect(okuma('dailies')).toBe(2));
      await waitFor(() => expect(okuma('uretim-durum')).toBe(ud + 1));
      await new Promise((r) => setTimeout(r, 500));
      expect(okuma('uretim-durum')).toBe(ud + 1);
      expect(f.mock.calls.filter(([, i]) => (i as RequestInit | undefined)?.method)).toEqual([]);
    });

    it('rehber bitmişken Çekim\'in alt eyleminde "Sıradaki adıma dön"', async () => {
      const HEPSI_ = { ...SAYFA, simdi: null, yapilan: 8, adimlar: SAYFA.adimlar.map((a) => ({ ...a, durum: 'yapildi', onay: false })) };
      stub((url) => (url.endsWith('/akis-sayfa') || !url.includes('/projects/f/') ? { govde: HEPSI_ } : govde(url)));
      render(<AkisSayfaGorunumu slug="f" projectState={{ gui_stages: evreler({ storyboard: 'TAMAM', besteci: 'TAMAM', ses: 'SIRADAKI' }) } as never} />);
      await git('Çekim');
      const eylem = await screen.findByTestId('akis-adim-eylemi');
      expect(within(eylem).getByRole('button', { name: 'Sıradaki adıma dön: 10 Ses & miks' })).toBeInTheDocument();
    });
  });

  it('FilmWorkspace akis2: Çekim adımı projectState, telemetry ve onJobStarted\'ı eski sekmedeki gibi alır', async () => {
    stub();
    const onJobsChanged = vi.fn();
    const telemetry = { gpu: { busy: false, active_job_id: null } } as never;
    render(<FilmWorkspace slug="f" stage="akis2" onStage={vi.fn()} telemetry={telemetry}
      notify={vi.fn()} onJobsChanged={onJobsChanged} onProjectsChanged={vi.fn()} />);
    aracProplari.CekimKuyrukView = [];
    await git('Çekim');
    await screen.findByTestId('arac-CekimKuyrukView');
    await waitFor(() => expect(aracProplari.CekimKuyrukView.at(-1)?.projectState).toMatchObject({ title: 'f', aspect: '16:9' }));
    const p = aracProplari.CekimKuyrukView.at(-1)!;
    // Tek ek: isteğe bağlı `disSecim` (yan kolon / çekmece plan seçimi; spec R2).
    expect(Object.keys(p).sort()).toEqual(['disSecim', 'notify', 'onJobStarted', 'projectState', 'refreshTick', 'slug', 'telemetry']);
    expect(p.telemetry).toBe(telemetry);
    expect(p.slug).toBe('f');
    (p.onJobStarted as (id: string) => void)('j1');
    expect(onJobsChanged).toHaveBeenCalledTimes(1);
  });
});

describe('Başlık, alt eylem ve üst çubuk 13 adımı kapsar', () => {
  const HEPSI = { ...SAYFA, simdi: null, yapilan: 8, adimlar: SAYFA.adimlar.map((a) => ({ ...a, durum: 'yapildi', onay: false })) };
  const evreler = (durumlar: Record<string, string>) => ['storyboard', 'besteci', 'ses', 'cekim', 'dailies', 'kurgu', 'master', 'lisans']
    .map((id, index) => ({ id, index, name: id, status: durumlar[id] ?? 'BEKLIYOR', meta: `${id} meta` }));
  const stateOf = (durumlar: Record<string, string>) => ({ title: 'Deniz Filmi', aspect: '2.39:1', fps: 24, gui_stages: evreler(durumlar) }) as never;
  const baslik = () => screen.getByTestId('akis-baslik');
  // Her adımda üç kolonun tek alt eylemi (hazırlık, kapı ve üretim): Geri / dön / Devam davranışı aynı.
  const cubuk = () => screen.getByTestId('akis-adim-eylemi');

  it('üretim adımında başlık "<N Ad> · <özet> · <etiket> · adım N/12" taşır; durum bilinmiyorsa etiket yoktur', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" projectState={stateOf({ kurgu: 'SIRADAKI' })} />);
    await git('Kurgu');
    expect(baslik()).toHaveTextContent('8 Kurgu');
    expect(baslik()).toHaveTextContent('kurgu meta');
    expect(baslik()).toHaveTextContent('Sıradaki · adım 8/12');
  });

  it('gui_stages yokken üretim başlığında yalnız "adım N/12" vardır', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" />);
    await git('Dailies');
    expect(baslikKendi()).toMatch(/^7 Dailies\s*adım 7\/12$/);
  });

  it('Devam ve Geri kapı ile üretim arasındaki sınırı geçer; kapı başlığı "KİLİT 1 · … · kapı"', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" />);
    await git('Kapılar');
    expect(baslik()).toHaveTextContent('KİLİT 1');
    expect(baslik()).toHaveTextContent('Bilinmiyor · kapı');
    await userEvent.click(within(cubuk()).getByRole('button', { name: 'Devam → 6 Çekim' }));
    expect(baslik()).toHaveTextContent('adım 6/12');
    await userEvent.click(within(cubuk()).getByRole('button', { name: '← Geri: KİLİT 1' }));
    expect(baslik()).toHaveTextContent('KİLİT 1');
    await userEvent.click(within(cubuk()).getByRole('button', { name: '← Geri: 5 Animatik' }));
    expect(baslik()).toHaveTextContent('adım 5/12');
  });

  it('hazırlık: "Şimdiki adıma dön" simdi adımına gider; simdi seçiliyken görünmez', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" />);
    await menu();
    expect(within(cubuk()).queryByRole('button', { name: /adıma dön/ })).toBeNull();
    await git('Kurgu');
    await userEvent.click(within(cubuk()).getByRole('button', { name: 'Şimdiki adıma dön: Ton ve stil' }));
    expect(baslik()).toHaveTextContent('Ton ve stil');
  });

  it('rehber bitmiş: "Sıradaki adıma dön: <N Ad>" 12 sırasında ilk "sıradaki" üretim adımına gider (Kurgu, Ses\'ten önce)', async () => {
    stub(() => ({ govde: HEPSI }));
    render(<AkisSayfaGorunumu slug="f" projectState={stateOf({ storyboard: 'TAMAM', besteci: 'TAMAM', ses: 'SIRADAKI', kurgu: 'SIRADAKI' })} />);
    const nav = await menu();
    expect(within(nav).getByRole('button', { name: /^8 Kurgu/ })).toHaveAttribute('aria-current', 'step');
    expect(within(cubuk()).queryByRole('button', { name: /adıma dön/ })).toBeNull();
    await git('Kapılar');
    expect(within(cubuk()).queryByRole('button', { name: /Şimdiki adıma dön/ })).toBeNull();
    await userEvent.click(within(cubuk()).getByRole('button', { name: 'Sıradaki adıma dön: 8 Kurgu' }));
    expect(within(nav).getByRole('button', { name: /^8 Kurgu/ })).toHaveAttribute('aria-current', 'step');
  });

  it('rehber bitmiş ve "sıradaki" üretim adımı yoksa dönüş düğmesi gizlenir', async () => {
    stub(() => ({ govde: HEPSI }));
    render(<AkisSayfaGorunumu slug="f" projectState={stateOf({})} />);
    await git('Kapılar');
    expect(within(cubuk()).queryByRole('button', { name: /adıma dön/ })).toBeNull();
  });

  it('üst çubuk film başlığını, en-boy ve fps bilgisini taşır; başlık yoksa slug', async () => {
    stub();
    const { rerender } = render(<AkisSayfaGorunumu slug="f" projectState={stateOf({})} />);
    await menu();
    const ust = screen.getByRole('banner');
    expect(ust).toHaveTextContent('Deniz Filmi');
    expect(ust).toHaveTextContent('2.39:1 · 24 fps');
    rerender(<AkisSayfaGorunumu slug="f" projectState={{ title: '', aspect: '16:9', fps: 25 } as never} />);
    expect(screen.getByRole('banner')).toHaveTextContent('f');
  });

  it('"Yenile" ve "Finder\'da aç" verilen işleyicileri çağırır; işleyici yoksa düğme yoktur', async () => {
    stub();
    const onYenile = vi.fn();
    const onFinder = vi.fn();
    const { unmount } = render(<AkisSayfaGorunumu slug="f" onDurumYenile={onYenile} onFinderAc={onFinder} />);
    await menu();
    const ust = screen.getByRole('banner');
    await userEvent.click(within(ust).getByRole('button', { name: 'Yenile' }));
    await userEvent.click(within(ust).getByRole('button', { name: "Finder'da aç" }));
    expect(onYenile).toHaveBeenCalledTimes(1);
    expect(onFinder).toHaveBeenCalledTimes(1);
    unmount();
    render(<AkisSayfaGorunumu slug="f" />);
    await menu();
    expect(screen.queryByRole('button', { name: "Finder'da aç" })).toBeNull();
    expect(within(screen.getByRole('banner')).queryByRole('button', { name: 'Yenile' })).toBeNull();
  });

  it('"Yenile" yenileme sürerken devre dışıdır', async () => {
    stub();
    render(<AkisSayfaGorunumu slug="f" onDurumYenile={vi.fn()} durumYenileniyor />);
    await menu();
    expect(within(screen.getByRole('banner')).getByRole('button', { name: 'Yenile' })).toBeDisabled();
  });

  it('FilmWorkspace akis2: Yenile ve Finder\'da aç eski şeritle aynı uçlara aynı gövdeyle gider', async () => {
    const f = stub((url) => (url.endsWith('/durum/refresh') ? { govde: { state: { title: 'Yeni Ad', aspect: '16:9', fps: 24, gui_stages: [] } } } : { govde: SAYFA }));
    render(<FilmWorkspace slug="f" stage="akis2" onStage={vi.fn()} telemetry={null}
      notify={vi.fn()} onJobsChanged={vi.fn()} onProjectsChanged={vi.fn()} />);
    await menu();
    const ust = screen.getByRole('banner');
    await userEvent.click(within(ust).getByRole('button', { name: 'Yenile' }));
    await waitFor(() => expect(f.mock.calls.some(([u, i]) => String(u).endsWith('/api/projects/f/durum/refresh') && (i as RequestInit).method === 'POST')).toBe(true));
    await waitFor(() => expect(screen.getByRole('banner')).toHaveTextContent('Yeni Ad'));
    await userEvent.click(within(screen.getByRole('banner')).getByRole('button', { name: "Finder'da aç" }));
    const reveal = f.mock.calls.find(([u]) => String(u).endsWith('/api/system/reveal'));
    expect(reveal).toBeDefined();
    expect((reveal![1] as RequestInit).method).toBe('POST');
    expect(JSON.parse(String((reveal![1] as RequestInit).body))).toEqual({ slug: 'f', rel_path: '.' });
  });

  it('rehber bitmiş, state yükleniyor (null): üretim ekranı yerine "Yükleniyor…" gösterilir; state gelince doğru adım açılır', async () => {
    stub(() => ({ govde: HEPSI }));
    const { rerender } = render(<AkisSayfaGorunumu slug="f" projectState={null} />);
    await menu();
    expect(screen.queryByTestId('arac-StoryboardView')).toBeNull();
    expect(within(screen.getByRole('main')).getByRole('status')).toHaveTextContent('Yükleniyor…');
    rerender(<AkisSayfaGorunumu slug="f" projectState={stateOf({ storyboard: 'TAMAM', besteci: 'SIRADAKI' })} />);
    expect(await screen.findByTestId('arac-BesteciView')).toBeInTheDocument();
    expect(screen.queryByTestId('arac-StoryboardView')).toBeNull();
  });

  it.each([['TAMAM', 'skor', /^9 Skor/], ['BEKLIYOR', 'animatik', /^5 Animatik/]])(
    '#/film/f/besteci state yüklenirken (null) çözülmez; storyboard %s gelince "%s" seçilir, adres geçmişe eklenmeden bir kez düzelir',
    async (sb, kanonik, oge) => {
      stub(() => ({ govde: HEPSI }));
      const onAdres = vi.fn();
      const { rerender } = render(<AkisSayfaGorunumu slug="f" adres="besteci" onAdres={onAdres} projectState={null} />);
      await menu();
      expect(onAdres).not.toHaveBeenCalled();
      expect(within(screen.getByRole('main')).getByRole('status')).toHaveTextContent('Yükleniyor…');
      rerender(<AkisSayfaGorunumu slug="f" adres="besteci" onAdres={onAdres} projectState={stateOf({ storyboard: sb })} />);
      await waitFor(() => expect(onAdres).toHaveBeenCalledWith(kanonik, true));
      expect(onAdres).toHaveBeenCalledTimes(1);
      expect(onAdres.mock.calls.some(([, yerine]) => yerine === false)).toBe(false);
      expect(seciliAdim()).toMatch(oge);
      // Arka plan yenilemesi ya da aynı adresin geri gelmesi yeniden düzeltmez.
      rerender(<AkisSayfaGorunumu slug="f" adres={kanonik} onAdres={onAdres} projectState={stateOf({ storyboard: sb })} />);
      expect(onAdres).toHaveBeenCalledTimes(1);
      expect(seciliAdim()).toMatch(oge);
    });

  it('rehber bitmemiş + storyboard onaylı: #/film/f/besteci state gelene kadar çözülmez, sonra 9 Skor ve adres "skor" (geçmişe eklenmeden)', async () => {
    stub();
    const onAdres = vi.fn();
    const { rerender } = render(<AkisSayfaGorunumu slug="f" adres="besteci" onAdres={onAdres} projectState={null} />);
    await menu();
    expect(onAdres).not.toHaveBeenCalled();
    rerender(<AkisSayfaGorunumu slug="f" adres="besteci" onAdres={onAdres} projectState={stateOf({ storyboard: 'TAMAM' })} />);
    await waitFor(() => expect(onAdres).toHaveBeenCalledWith('skor', true));
    expect(onAdres).toHaveBeenCalledTimes(1);
    expect(seciliAdim()).toMatch(/^9 Skor/);
  });

  it('rehber bitmemişken state hiç gelmezse 4 sn sonra besteci yedek kuralla çözülür (Animatik)', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      stub();
      const onAdres = vi.fn();
      render(<AkisSayfaGorunumu slug="f" adres="besteci" onAdres={onAdres} projectState={null} />);
      await menu();
      await act(async () => { await vi.advanceTimersByTimeAsync(3900); });
      expect(onAdres).not.toHaveBeenCalled();
      await act(async () => { await vi.advanceTimersByTimeAsync(200); });
      await waitFor(() => expect(onAdres).toHaveBeenCalledWith('animatik', true));
    } finally {
      vi.useRealTimers();
    }
  });

  it('state 4 sn içinde gelmezse seçim yedek adıma sabitlenir ve ekran açılır', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      stub(() => ({ govde: HEPSI }));
      render(<AkisSayfaGorunumu slug="f" projectState={null} />);
      await menu();
      expect(screen.queryByTestId('arac-StoryboardView')).toBeNull();
      await act(async () => { await vi.advanceTimersByTimeAsync(3900); });
      expect(screen.queryByTestId('arac-StoryboardView')).toBeNull();
      await act(async () => { await vi.advanceTimersByTimeAsync(200); });
      expect(await screen.findByTestId('arac-StoryboardView')).toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });
});

describe('Onayı geri alınca seçim yerinde kalır', () => {
  const ONAYLI = { ...SAYFA, simdi: 'sahneler', yapilan: 4, adimlar: SAYFA.adimlar.map((a) => (a.id === 'gorsel_kurallar' || a.id === 'senaryo' ? { ...a, durum: 'yapildi' } : a)) };

  it('yapildi -> bekleniyor olunca seçili adım şimdi olur, ileri atlama ve yönlendirme iletisi yok', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      let silindi = false;
      const f = stub((_url, init) => {
        if (init?.method === 'DELETE') { silindi = true; return { govde: {} }; }
        return { govde: silindi ? SAYFA : ONAYLI };
      });
      render(<AkisSayfaGorunumu slug="f" />);
      await git('Ton ve stil');
      expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Ton ve stil');
      await userEvent.click(screen.getByRole('button', { name: 'Onayı geri al' }));
      await userEvent.click(screen.getByRole('button', { name: 'Evet, geri al' }));
      await act(async () => { await vi.advanceTimersByTimeAsync(5100); });
      await waitFor(() => expect(screen.getByRole('button', { name: 'Onayla' })).toBeInTheDocument());
      expect(f.mock.calls.filter(([, i]) => i?.method === 'DELETE')).toHaveLength(1);
      expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Ton ve stil');
      expect(screen.queryByText(/Sıradaki adıma geçildi/)).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });
});

describe('13 adım: adresler, uretim-durum ve müzik sırası', () => {
  const UD = {
    muzik_modu: 'music_first', muzik_modu_kayitli: false,
    kilit_1: { durum: 'ok', zaman: '2026-12-01T10:00', not: 'Tahta tamam', kaynak: 'yonetmen' },
    kilit_2: { durum: 'yok', zaman: null, not: null, kaynak: null },
    look_dna: { var: true, kilitli: false, uyari_sayisi: 0 }, niyet_bayat: [], tahta_sayisi: 2, animatik_sayisi: 0,
    maketli_cue_sayisi: 0, take_sayisi: 0, klip_sayisi: 0, tema_bayat: [], miks: 'yok', lisans: 'yok', hatalar: [],
  };
  const udStub = (ud: unknown = UD, durum = 200) => stub((url) => (url.endsWith('/uretim-durum')
    ? (durum === 200 ? { govde: ud } : { ok: false, status: durum, govde: { detail: 'Not Found' } }) : { govde: SAYFA }));
  const yazanlar = (f: ReturnType<typeof stub>) => f.mock.calls.filter(([, i]) => (i as RequestInit | undefined)?.method)
    .map(([u, i]) => `${(i as RequestInit).method} ${String(u)}`);

  it('#/film/x/besteci: Storyboard onaylı değilken 5 Animatik seçilir ve adres geçmişe eklenmeden "animatik" olur', async () => {
    stub();
    const onAdres = vi.fn();
    render(<AkisSayfaGorunumu slug="f" adres="besteci" onAdres={onAdres} />);
    await waitFor(() => expect(onAdres).toHaveBeenCalledWith('animatik', true));
    expect(onAdres).toHaveBeenCalledTimes(1);
    expect(seciliAdim()).toMatch(/^5 Animatik/);
    expect(await screen.findByTestId('arac-BesteciView')).toBeInTheDocument();
  });

  it('besteci: Storyboard tamamken 9 Skor; Animatik ↔ Skor aynı BesteciView\'in iki ayrı örneği (yeniden bağlanır)', async () => {
    stub();
    const onAdres = vi.fn();
    const st = { gui_stages: [{ id: 'storyboard', index: 0, name: 'storyboard', status: 'TAMAM', meta: '' }] } as never;
    render(<AkisSayfaGorunumu slug="f" adres="besteci" onAdres={onAdres} projectState={st} />);
    await waitFor(() => expect(onAdres).toHaveBeenCalledWith('skor', true));
    await screen.findByTestId('arac-BesteciView');
    const once = aracProplari.BesteciView?.length ?? 0;
    await git('Animatik');
    expect(await screen.findByRole('region', { name: 'Animatik: bu adımın işi' })).toBeInTheDocument();
    expect(aracProplari.BesteciView.length).toBeGreaterThan(once);
  });

  it.each([['anlatim', '2 Senaryo & Look', 'Brief'], ['temel', '1 Başlangıç', 'Temel bilgiler']])('"%s" adresi %s + o alt sekme; adres kanonik (yazılmaz)', async (adres, adim, sekme) => {
    stub();
    const onAdres = vi.fn();
    render(<AkisSayfaGorunumu slug="f" adres={adres} onAdres={onAdres} />);
    await waitFor(() => expect(seciliAdim()).toMatch(new RegExp(`^${adim}`)));
    expect(screen.getByRole('tab', { name: sekme })).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent(`${adim} · ${sekme}`);
    expect(onAdres).not.toHaveBeenCalled();
  });

  it.each([['kapilar', 'kilit-1', /^K1 /], ['lisans', 'teslim', /^12 Teslim/], ['look', 'look:anayasa', /^2 Senaryo & Look/], ['sureklilik', 'kimlikler', /^3 Süreklilik/]])(
    '"%s" → "%s" (geçmişe eklemeden)', async (adres, kanonik, oge) => {
      stub();
      const onAdres = vi.fn();
      render(<AkisSayfaGorunumu slug="f" adres={adres} onAdres={onAdres} />);
      await waitFor(() => expect(onAdres).toHaveBeenCalledWith(kanonik, true));
      expect(seciliAdim()).toMatch(oge);
    });

  it('alt sekme tıklaması adresi geçmişe ekleyerek yazar; "Bölge ve lisans" sekmesi "bolge" adresidir', async () => {
    stub();
    const onAdres = vi.fn();
    render(<AkisSayfaGorunumu slug="f" adres="temel" onAdres={onAdres} />);
    await screen.findByRole('tab', { name: 'Temel bilgiler' });
    // Brief sekmeleri: Bölge ve lisans önce, sonra Temel bilgiler; Anlatım Brief'te yok (Senaryo'nun ilk sekmesi).
    expect(within(screen.getByRole('tablist', { name: 'Bu adımın bölümleri' })).getAllByRole('tab').map((t) => t.textContent))
      .toEqual(['Bölge ve lisans', 'Temel bilgiler']);
    await userEvent.click(screen.getByRole('tab', { name: 'Bölge ve lisans' }));
    expect(onAdres).toHaveBeenLastCalledWith('bolge', false);
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('1 Başlangıç · Bölge ve lisans');
    // Bölge sekmesi Kapılar adımının sırada şeridini göstermez (yalnız aynı form).
    expect(screen.queryByRole('button', { name: 'Kilidi aç' })).toBeNull();
  });

  it('uretim-durum 404 (eski sunucu): sayfa çalışır, kapılar "bilinmiyor", Senaryo > Müzik sırası okunamadı notu, yazma yok', async () => {
    const f = udStub(null, 404);
    render(<AkisSayfaGorunumu slug="f" />);
    const nav = await menu();
    expect(within(nav).getByRole('button', { name: /^K1 / })).toHaveAccessibleName(/^K1 Ön prodüksiyon onayı, bilinmiyor/);
    expect(within(nav).getByRole('button', { name: /^K2 / })).toHaveAccessibleName(/^K2 Picture lock, bilinmiyor/);
    expect(nav.querySelectorAll('.s13-kilitli')).toHaveLength(0);
    await git('Kapılar');
    expect(screen.getByRole('region', { name: 'KİLİT 1 · Ön prodüksiyon onayı' })).toHaveTextContent('Kilit durumu bilinmiyor');
    await adimaGit(/^2 Senaryo/);
    await userEvent.click(screen.getByRole('tab', { name: 'Müzik sırası' }));
    expect(screen.getByText(/Müzik sırası okunamadı/)).toBeInTheDocument();
    expect(screen.queryByRole('radiogroup', { name: 'Müzik sırası' })).toBeNull();
    expect(yazanlar(f)).toEqual([]);
  });

  it('uretim-durum varsa: K1 kilitli; K2 kapısı kaydı, notu ve düğmeleri gösterir ama kendiliğinden yazmaz; alt eylem yalnız odağı not kutusuna taşır (R12); Look DNA kolonlarda', async () => {
    const f = udStub();
    render(<AkisSayfaGorunumu slug="f" />);
    const nav = await menu();
    await waitFor(() => expect(within(nav).getByRole('button', { name: /^K1 / })).toHaveAccessibleName(/kilitli/));
    await git('KİLİT 2');
    const panel = screen.getByRole('region', { name: 'KİLİT 2 · Picture lock' });
    expect(panel).toHaveTextContent('Kayıt: yok (onay verilmedi)');
    expect(panel).toHaveTextContent('Pilot durak 2 burada durur.');
    expect(panel).toHaveTextContent('Picture lock bilgi amaçlıdır, hiçbir komutu engellemez.');
    expect(within(panel).getByRole('button', { name: 'Picture lock ver' })).toBeDisabled();
    expect(within(panel).queryByRole('button', { name: "Picture lock'u kaldır" })).toBeNull();
    const alt = within(screen.getByTestId('akis-adim-eylemi')).getByRole('button', { name: 'Onaya git → 9 Skor' });
    await userEvent.click(alt);
    expect(within(panel).getByLabelText('Yönetmenin sözü')).toHaveFocus();
    expect(seciliAdim()).toMatch(/^K2 /);
    expect(yazanlar(f)).toEqual([]);
    await git('Ton ve stil');
    const sag = screen.getByRole('complementary', { name: /^Sonraki adım bunu kullanacak: 3 Süreklilik/ });
    expect(sag).toHaveTextContent('kilitli değil');
  });

  it('müzik sırası: açılışta yazmaz; Picture-First tıklanınca yalnız PUT /muzik-modu; şerit sırası değişmez (R13)', async () => {
    let ud: Record<string, unknown> = UD;
    const f = stub((url, init) => {
      if (url.endsWith('/muzik-modu') && init?.method === 'PUT') { ud = { ...UD, muzik_modu: 'picture_first', muzik_modu_kayitli: true }; return { govde: ud }; }
      return url.endsWith('/uretim-durum') ? { govde: ud } : { govde: SAYFA };
    });
    render(<AkisSayfaGorunumu slug="f" adres="muzik" />);
    const nav = await menu();
    const sira = () => within(nav).getAllByRole('button').map((d) => d.getAttribute('aria-label')?.split(',')[0]);
    const once = sira();
    const grup = await screen.findByRole('radiogroup', { name: 'Müzik sırası' });
    expect(yazanlar(f)).toEqual([]);
    const udOkuma = () => f.mock.calls.filter(([u]) => String(u).endsWith('/uretim-durum')).length;
    const okumaOnce = udOkuma();
    await userEvent.click(within(grup).getByRole('radio', { name: /Picture-First/ }));
    await waitFor(() => expect(yazanlar(f)).toEqual(['PUT /api/projects/f/muzik-modu']));
    await waitFor(() => expect(within(grup).getByRole('radio', { name: /Picture-First/ })).toBeChecked());
    expect(sira()).toEqual(once);
    // Tıklama tam bir okuma yapar (yazım dinleyicisinin gecikmeli okuması iptal edilir).
    await new Promise((r) => setTimeout(r, 600));
    expect(udOkuma()).toBe(okumaOnce + 1);
  });

  it('müzik sırası Senaryo\'nun ilk sekmesidir (Anlatım\'dan önce); Temel bilgilerde yoktur; başlık seçili modu yazar', async () => {
    udStub();
    const onAdres = vi.fn();
    render(<AkisSayfaGorunumu slug="f" adres="temel" onAdres={onAdres} />);
    await screen.findByRole('tab', { name: 'Temel bilgiler' });
    expect(screen.queryByRole('radiogroup', { name: 'Müzik sırası' })).toBeNull();
    await adimaGit(/^2 Senaryo/);
    const sekmeler = within(screen.getByRole('tablist', { name: 'Bu adımın bölümleri' })).getAllByRole('tab').map((t) => t.textContent);
    expect(sekmeler.slice(0, 3)).toEqual(['Müzik sırası', 'Brief', 'Sinopsis']);
    await userEvent.click(screen.getByRole('tab', { name: 'Müzik sırası' }));
    expect(onAdres).toHaveBeenLastCalledWith('muzik', false);
    expect(await screen.findByRole('radiogroup', { name: 'Müzik sırası' })).toBeInTheDocument();
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('2 Senaryo & Look · Müzik sırası');
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Music-First · adım 2/12');
  });

  describe('Faz 4: kilit kapıları, eskimiş, Look ve Teslim', () => {
    const HEPSI_ = { ...SAYFA, simdi: null, yapilan: 8, adimlar: SAYFA.adimlar.map((a) => ({ ...a, durum: 'yapildi', onay: false })) };
    const evre = (d: Record<string, string>) => ['storyboard', 'besteci', 'ses', 'cekim', 'dailies', 'kurgu', 'master', 'lisans']
      .map((id, index) => ({ id, index, name: id, status: d[id] ?? 'BEKLIYOR', meta: '' }));
    const st = (d: Record<string, string>) => ({ title: 'f', aspect: '16:9', fps: 24, territory: ['TR', 'DE'], gui_stages: evre(d) }) as never;
    const udli = (ud: object, sayfa: object = HEPSI_, ek: (u: string) => unknown = () => undefined) => stub((url) => {
      if (url.endsWith('/uretim-durum')) return { govde: ud };
      const g = ek(url);
      return g !== undefined ? { govde: g } : { govde: sayfa };
    });

    it('KİLİT 2 bayat + Skor tamam: şeritte, başlıkta ve sol kolonda "eskimiş" + neden; satır KİLİT 2\'ye götürür; hiçbir şey silinmez/yazılmaz', async () => {
      const f = udli({ ...UD, kilit_2: { durum: 'bayat', zaman: null, not: 'Kesim', kaynak: 'yonetmen' } });
      render(<AkisSayfaGorunumu slug="f" projectState={st({ storyboard: 'TAMAM', besteci: 'TAMAM' })} />);
      const nav = await menu();
      const skor = await within(nav).findByRole('button', { name: /^9 Skor, eskimiş/ });
      expect(skor).toHaveAttribute('title', 'KİLİT 2 eskidi: kesim kilitten sonra değişti');
      expect(within(nav).getByRole('button', { name: /^K2 / })).toHaveAccessibleName(/^K2 Picture lock, eskimiş/);
      await git('Skor');
      expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Eskimiş: KİLİT 2 eskidi: kesim kilitten sonra değişti');
      const sol = screen.getByRole('complementary', { name: 'Önceki adımdan gelen' });
      await yanAc(sol);
      expect(sol).toHaveTextContent('Eskimiş · KİLİT 2');
      await userEvent.click(within(sol).getByRole('button', { name: 'Git: Eskimiş · KİLİT 2' }));
      expect(seciliAdim()).toMatch(/^K2 /);
      expect(screen.getByRole('region', { name: 'KİLİT 2 · Picture lock' })).toHaveTextContent('Kayıt: bayat (içerik kilitten sonra değişti)');
      expect(yazanlar(f)).toEqual([]);
    });

    it('KİLİT 1 kaldırıldı: çıktısı olan Dailies eskimiş, take\'siz Çekim boş kalır ve sol kolonda "izlenmiyor" der; gezinme engellenmez', async () => {
      udli({ ...UD, kilit_1: { durum: 'kaldirildi', zaman: '2026-12-01T11:00', not: null, kaynak: null }, take_sayisi: 0 });
      render(<AkisSayfaGorunumu slug="f" projectState={st({ storyboard: 'TAMAM', dailies: 'SIRADAKI' })} />);
      const nav = await menu();
      await within(nav).findByRole('button', { name: /^7 Dailies, eskimiş, KİLİT 1 eskidi: kilit kaldırıldı, 2026-12-01T11:00/ });
      expect(within(nav).getByRole('button', { name: /^6 Çekim/ })).toHaveAccessibleName(/^6 Çekim, boş/);
      await git('Çekim');
      expect(ozetDugmesi(screen.getByRole('complementary', { name: 'Önceki adımdan gelen' }))).toHaveTextContent('izlenmiyor (bu adımın kendi sinyali yok)');
      expect(baslikKendi()).not.toMatch(/Eskimiş/);
      await git('Dailies');
      expect(await screen.findByTestId('arac-DailiesView')).toBeInTheDocument();
      expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Eskimiş: KİLİT 1 eskidi');
    });

    it('Senaryo & Look: look_dna kilitli → şeritte "kilitli", sağ kolonda Look DNA kilitli', async () => {
      udli({ ...UD, look_dna: { var: true, kilitli: true, uyari_sayisi: 0 } });
      render(<AkisSayfaGorunumu slug="f" projectState={st({})} />);
      const nav = await menu();
      await adimaGit(/^2 Senaryo & Look/);
      await waitFor(() => expect(within(nav).getByRole('button', { name: /^2 Senaryo & Look/ })).toHaveAccessibleName(/^2 Senaryo & Look, kilitli, Look DNA kilitli/));
      expect(screen.getByRole('complementary', { name: /^Sonraki adım bunu kullanacak: 3 Süreklilik/ })).toHaveTextContent(/Look DNA\s*kilitli/);
    });

    it('Teslim: sol kolonda lisans raporu "kurgudan eski", sağda bölge; son adım metni; yazan yol yok', async () => {
      const f = udli({ ...UD, lisans: 'eski' }, HEPSI_, (u) => (u.endsWith('/master') ? { masters: [{ name: 'm.mov' }], license_report_exists: true } : undefined));
      render(<AkisSayfaGorunumu slug="f" projectState={st({})} />);
      await menu();
      await git('Lisans');
      const sol = screen.getByRole('complementary', { name: 'Önceki adımdan gelen' });
      await waitFor(() => expect(sol).toHaveTextContent('var · kurgudan eski'));
      expect(screen.getByRole('complementary', { name: 'Son adım' })).toHaveTextContent('TR, DE');
      expect(within(screen.getByTestId('akis-adim-eylemi')).getByRole('status')).toHaveTextContent('Lisans raporu kurgudan eski');
      expect(yazanlar(f)).toEqual([]);
    });

    it('her adımı gezmek, kapıların alt eylemine tıklamak ve yeniden çizmek tek bir yazma isteği göndermez', async () => {
      const f = udli({ ...UD, kilit_1: { durum: 'yok', zaman: null, not: null, kaynak: null } });
      render(<AkisSayfaGorunumu slug="f" projectState={st({ storyboard: 'TAMAM' })} />);
      await menu();
      for (const ad of ['Temel bilgiler', 'Ton ve stil', 'Kapılar', 'Çekim', 'Dailies', 'Kurgu', 'KİLİT 2', 'Skor', 'Ses & Miks', '4K Master', 'Lisans', 'Kapılar']) await git(ad);
      await userEvent.click(within(screen.getByTestId('akis-adim-eylemi')).getByRole('button', { name: 'Onaya git → 6 Çekim' }));
      expect(within(screen.getByRole('region', { name: 'KİLİT 1 · Ön prodüksiyon onayı' })).getByLabelText('Yönetmenin sözü')).toHaveFocus();
      await git('KİLİT 2');
      await userEvent.click(within(screen.getByTestId('akis-adim-eylemi')).getByRole('button', { name: 'Onaya git → 9 Skor' }));
      await new Promise((r) => setTimeout(r, 450));
      expect(yazanlar(f)).toEqual([]);
    });

    // Gerçek FilmWorkspace bağlantısı: kapı yazımından sonra yalnız salt okunur GET state (loadState); `durum/refresh`
    // POST'u, "Durum dosyadan yeniden okundu." bildirimi ve tik artışı (gömülü araçların yeniden yüklenmesi) yok.
    const kapiYazimi = async (o: { tur: 1 | 2; ilk: string; sonra: string; yol: string; yontem: 'POST' | 'DELETE'; basarisiz?: boolean }) => {
      const kilit = (durum: string) => ({ durum, zaman: 'z', not: 'n', kaynak: durum === 'yok' ? null : 'yonetmen' });
      let ud: Record<string, unknown> = { ...UD, kilit_1: kilit(o.tur === 1 ? o.ilk : 'ok'), kilit_2: kilit(o.tur === 2 ? o.ilk : 'yok') };
      const f = stub((url, init) => {
        if (url.endsWith(o.yol) && init?.method === o.yontem) {
          if (o.basarisiz) return { ok: false, status: 409, govde: { detail: 'sunucu reddetti' } };
          ud = { ...ud, [o.tur === 1 ? 'kilit_1' : 'kilit_2']: kilit(o.sonra) };
          return { govde: { ok: true } };
        }
        return url.endsWith('/uretim-durum') ? { govde: ud } : { govde: HEPSI_ };
      });
      const notify = vi.fn();
      render(<FilmWorkspace slug="f" stage={o.tur === 1 ? 'kilit-1' : 'kilit-2'} onStage={vi.fn()} telemetry={null}
        notify={notify} onJobsChanged={vi.fn()} onProjectsChanged={vi.fn()} />);
      const ad = o.tur === 1 ? 'KİLİT 1 · Ön prodüksiyon onayı' : 'KİLİT 2 · Picture lock';
      const kapi = await screen.findByRole('region', { name: ad });
      await waitFor(() => expect(kapi).not.toHaveTextContent('Kayıt: bilinmiyor'));
      await new Promise((r) => setTimeout(r, 450));
      const say = (yol: string) => f.mock.calls.filter(([u, i]) => String(u) === yol && !(i as RequestInit | undefined)?.method).length;
      const once = { ud: say('/api/projects/f/uretim-durum'), st: say('/api/projects/f/state'), brief: say('/api/projects/f/brief') };
      return { f, notify, kapi, say, once };
    };
    const yazanlarHam = (f: ReturnType<typeof stub>) => f.mock.calls.filter(([, i]) => (i as RequestInit | undefined)?.method)
      .map(([u, i]) => `${(i as RequestInit).method} ${String(u)}`);

    it('FilmWorkspace: K1 kaldırma başarılı → tek DELETE, uretim-durum 1, GET state 1; durum/refresh, bildirim ve araç yeniden yüklemesi yok', async () => {
      const { f, notify, kapi, say, once } = await kapiYazimi({ tur: 1, ilk: 'ok', sonra: 'kaldirildi', yol: '/approvals/storyboard', yontem: 'DELETE' });
      await userEvent.click(within(kapi).getByRole('button', { name: 'Onayı kaldır' }));
      await userEvent.click(within(kapi).getByRole('button', { name: 'Evet, onayı kaldır' }));
      await waitFor(() => expect(kapi).toHaveTextContent('Kayıt: kaldırıldı'));
      await new Promise((r) => setTimeout(r, 450));
      expect(yazanlarHam(f)).toEqual(['DELETE /api/projects/f/approvals/storyboard']);
      expect(say('/api/projects/f/uretim-durum')).toBe(once.ud + 1);
      expect(say('/api/projects/f/state')).toBe(once.st + 1);
      expect(say('/api/projects/f/brief')).toBe(once.brief);
      expect(notify).not.toHaveBeenCalledWith('Durum dosyadan yeniden okundu.');
    });

    it('FilmWorkspace: K2 picture lock başarılı → tek POST, uretim-durum 1, GET state 1, bildirim yok', async () => {
      const { f, notify, kapi, say, once } = await kapiYazimi({ tur: 2, ilk: 'yok', sonra: 'ok', yol: '/approvals/picture-lock', yontem: 'POST' });
      await userEvent.type(within(kapi).getByLabelText('Yönetmenin sözü'), 'Kesim tamam');
      await userEvent.click(within(kapi).getByRole('button', { name: 'Picture lock ver' }));
      await waitFor(() => expect(kapi).toHaveTextContent('Kayıt: onaylı, kilitli'));
      await new Promise((r) => setTimeout(r, 450));
      expect(yazanlarHam(f)).toEqual(['POST /api/projects/f/approvals/picture-lock']);
      expect(say('/api/projects/f/uretim-durum')).toBe(once.ud + 1);
      expect(say('/api/projects/f/state')).toBe(once.st + 1);
      expect(notify).not.toHaveBeenCalledWith('Durum dosyadan yeniden okundu.');
    });

    it('FilmWorkspace: başarısız kapı yazımı → durum yeniden okunmaz, uretim-durum 1, hata kapıda', async () => {
      const { f, kapi, say, once } = await kapiYazimi({ tur: 2, ilk: 'yok', sonra: 'ok', yol: '/approvals/picture-lock', yontem: 'POST', basarisiz: true });
      await userEvent.type(within(kapi).getByLabelText('Yönetmenin sözü'), 'Kesim tamam');
      await userEvent.click(within(kapi).getByRole('button', { name: 'Picture lock ver' }));
      expect(await within(kapi).findByRole('alert')).toHaveTextContent('sunucu reddetti');
      await new Promise((r) => setTimeout(r, 450));
      expect(yazanlarHam(f)).toEqual(['POST /api/projects/f/approvals/picture-lock']);
      expect(say('/api/projects/f/uretim-durum')).toBe(once.ud + 1);
      expect(say('/api/projects/f/state')).toBe(once.st);
    });

    it('uretim-durum okuma hatasında (son veri dursa da) K1/K2 şeritte "bilinmiyor", kapı yazma sunmaz, alt eylem düz "Devam →"', async () => {
      let bozuk = false;
      stub((url) => (url.endsWith('/uretim-durum')
        ? (bozuk ? { ok: false, status: 500, govde: { detail: 'okunamadı' } } : { govde: { ...UD, kilit_1: { durum: 'yok', zaman: null, not: null, kaynak: null } } })
        : { govde: HEPSI_ }));
      const { rerender } = render(<AkisSayfaGorunumu slug="f" projectState={st({})} refreshTick={0} />);
      const nav = await menu();
      await git('Kapılar');
      await waitFor(() => expect(within(screen.getByTestId('akis-adim-eylemi')).getByRole('button', { name: 'Onaya git → 6 Çekim' })).toBeInTheDocument());
      bozuk = true;
      rerender(<AkisSayfaGorunumu slug="f" projectState={st({})} refreshTick={1} />);
      await waitFor(() => expect(within(nav).getByRole('button', { name: /^K1 / })).toHaveAccessibleName(/^K1 Ön prodüksiyon onayı, bilinmiyor/));
      expect(within(nav).getByRole('button', { name: /^K2 / })).toHaveAccessibleName(/^K2 Picture lock, bilinmiyor/);
      expect(within(screen.getByTestId('akis-adim-eylemi')).getByRole('button', { name: 'Devam → 6 Çekim' })).toBeInTheDocument();
      const kapi = screen.getByRole('region', { name: 'KİLİT 1 · Ön prodüksiyon onayı' });
      expect(kapi).toHaveTextContent('Kayıt: bilinmiyor');
      expect(within(kapi).queryByRole('button', { name: 'Ön prodüksiyonu onayla' })).toBeNull();
    });

    it('K1 onayı yalnız düğmeyle: POST /approvals/storyboard {note} gider, sonra uretim-durum yeniden okunur ve kapı kilitli görünür', async () => {
      let ud: Record<string, unknown> = { ...UD, kilit_1: { durum: 'yok', zaman: null, not: null, kaynak: null } };
      const f = stub((url, init) => {
        if (url.endsWith('/approvals/storyboard') && init?.method === 'POST') {
          ud = { ...ud, kilit_1: { durum: 'ok', zaman: 'z', not: 'Tahta tamam', kaynak: 'yonetmen' } };
          return { govde: { ok: true } };
        }
        return url.endsWith('/uretim-durum') ? { govde: ud } : { govde: HEPSI_ };
      });
      render(<AkisSayfaGorunumu slug="f" projectState={st({})} />);
      await menu();
      await git('Kapılar');
      const kapi = screen.getByRole('region', { name: 'KİLİT 1 · Ön prodüksiyon onayı' });
      await userEvent.type(within(kapi).getByLabelText('Yönetmenin sözü'), 'Tahta tamam');
      const okuma = () => f.mock.calls.filter(([u]) => String(u).endsWith('/uretim-durum')).length;
      const once = okuma();
      await userEvent.click(within(kapi).getByRole('button', { name: 'Ön prodüksiyonu onayla' }));
      await waitFor(() => expect(kapi).toHaveTextContent('Kayıt: onaylı, kilitli · yönetmen · z'));
      expect(yazanlar(f)).toEqual(['POST /api/projects/f/approvals/storyboard']);
      const post = f.mock.calls.find(([, i]) => (i as RequestInit | undefined)?.method === 'POST');
      expect(JSON.parse(String((post?.[1] as RequestInit).body))).toEqual({ note: 'Tahta tamam' });
      await new Promise((r) => setTimeout(r, 450));
      expect(okuma()).toBe(once + 1);
      expect(within(screen.getByTestId('akis-adim-eylemi')).getByRole('button', { name: 'Devam → 6 Çekim' })).toBeEnabled();
    });
  });
});

describe('Anlatım kaydı akış verisini tazeler (hızlı Kaydet + Devam gerilemesi)', () => {
  // Gerçek sunucudaki gibi: Anlatım adımı BriefView'in hikâye > anlatım panelini açar.
  const HEDEF = { sekme: 'brief', alt: 'hikaye', hikaye_sekmesi: 'anlatim' };
  const ONCE = { ...SAYFA, adimlar: SAYFA.adimlar.map((a) => (a.id === 'anlatim' ? { ...a, durum: 'bekleniyor', hedef: HEDEF } : a.id === 'gorsel_kurallar' ? { ...a, durum: 'sirada' } : a)), simdi: 'anlatim', yapilan: 1 };
  const SONRA = { ...SAYFA, adimlar: SAYFA.adimlar.map((a) => (a.id === 'anlatim' ? { ...a, hedef: HEDEF } : a.id === 'gorsel_kurallar' ? { ...a, durum: 'bekleniyor' } : a)) };

  it('PUT brief/anlatim sonrası pencere odağı ya da yoklama beklemeden akis-sayfa yeniden okunur; seçim yerinde kalır', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      let kaydedildi = false;
      const sira: string[] = [];
      stub((url, init) => {
        if (url.endsWith('/brief/anlatim') && init?.method === 'PUT') { kaydedildi = true; sira.push('PUT anlatim'); return { govde: { ok: true } }; }
        if (url.endsWith('/akis-sayfa')) { sira.push(kaydedildi ? 'GET akis-sayfa (sonra)' : 'GET akis-sayfa (önce)'); return { govde: kaydedildi ? SONRA : ONCE }; }
        return { govde: ONCE };
      });
      render(<AkisSayfaGorunumu slug="f" adres="anlatim" onAdres={vi.fn()} />);
      const alan = await screen.findByPlaceholderText(/Yağmurlu bir sabahı anlatan/);
      expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Şimdi · adım 2/12');
      await userEvent.type(alan, 'Liman gecesi, yaşlı bir balıkçı.');
      await userEvent.click(screen.getByRole('button', { name: 'Kaydet' }));
      await act(async () => { await vi.advanceTimersByTimeAsync(5100); });
      await waitFor(() => expect(sira).toContain('GET akis-sayfa (sonra)'));
      expect(sira.indexOf('GET akis-sayfa (sonra)')).toBeGreaterThan(sira.indexOf('PUT anlatim'));
      await waitFor(() => expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Yapıldı · adım 2/12'));
      expect(screen.getByTestId('akis-baslik')).toHaveTextContent('2 Senaryo & Look · Brief');
    } finally {
      vi.useRealTimers();
    }
  });

  it('1 Başlangıç > Temel bilgiler adımında eksik alan özeti üstte değil alt eylem düğmesinin yanında görünür', async () => {
    const eksik = {
      ...SAYFA,
      simdi: 'temel',
      adimlar: SAYFA.adimlar.map((a) => (a.id === 'temel' ? { ...a, durum: 'bekleniyor', ozet: 'Eksik: amaç, süre, platform' } : a)),
    };
    stub(() => ({ govde: eksik }));
    render(<AkisSayfaGorunumu slug="f" adres="temel" />);
    await screen.findByRole('tab', { name: 'Temel bilgiler' });
    expect(document.querySelector('#akis-orta-brief > p.akis-ozet')).toBeNull();
    expect(within(screen.getByTestId('akis-adim-eylemi')).getByRole('note')).toHaveTextContent('Eksik: amaç, süre, platform');
  });
});

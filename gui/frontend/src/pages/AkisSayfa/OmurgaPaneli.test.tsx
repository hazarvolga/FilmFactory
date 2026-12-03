import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Omurga, OmurgaAdim } from '../../lib/omurga';
import { bekleyenKarar, donusSecenekleri, kosuOzeti, seritHedefi } from '../../lib/omurga';
import { OmurgaPaneli } from './OmurgaPaneli';

const adim = (id: string, no: number | null, durum: OmurgaAdim['durum'], ek: Partial<OmurgaAdim> = {}): OmurgaAdim => ({
  id, ad: id, no, ekran: null, tur: 'adim', durum, neden: '', karar: 'karar_a', dogrulandi: false, sira_disi: false,
  oneri: null, dogrulayicilar: [], ...ek,
});

function omurga(ek: Partial<Omurga> = {}, adimlar?: OmurgaAdim[]): Omurga {
  return {
    kararlar: [{ id: 'karar_a', ad: 'Karar A: hikâye, look ve kimlikler' }, { id: 'k1', ad: 'K1: storyboard kilidi' }],
    adimlar: adimlar ?? [
      adim('temel', 1, 'gecti', { karar: null }),
      adim('sinopsis', 2, 'gecti', { ad: 'Sinopsis' }),
      adim('look_oneri', 3, 'gecti', { ad: 'Look önerisi' }),
      adim('sureklilik', 4, 'kaldi', { ad: 'Süreklilik kimlikleri', neden: 'amat çift kayıt',
        oneri: { eylem: 'Kimlikleri birleştir', hedef_adim: 'sureklilik' } }),
      adim('baglanti', 4, 'sirada', { ad: 'Bağlantı denetimi' }),
      adim('karar_a', null, 'bekliyor', { tur: 'karar', ad: 'Karar A: hikâye, look ve kimlikler', karar: null }),
      adim('plan_taslagi', 5, 'bekliyor', { karar: 'k1' }),
      adim('k1', null, 'bekliyor', { tur: 'karar', ad: 'K1: storyboard kilidi', karar: 'karar_a' }),
    ],
    siradaki: 'sureklilik', kosu: { hedef_karar: 'karar_a', kalan: 2 }, bitti: false, ozet: '1 adım kaldı', hatalar: [],
    ...ek,
  };
}

const KARAR_HAZIR = omurga({ kosu: { hedef_karar: 'karar_a', kalan: 0 } }, [
  adim('sinopsis', 2, 'gecti', { ad: 'Sinopsis' }),
  adim('look_oneri', 3, 'gecti', { ad: 'Look önerisi' }),
  adim('sureklilik', 4, 'gecti', { ad: 'Süreklilik kimlikleri' }),
  adim('karar_a', null, 'onay_bekliyor', { tur: 'karar', ad: 'Karar A: hikâye, look ve kimlikler', karar: null,
    neden: 'Yönetmen kararı bekleniyor.' }),
]);

type Yanit = { url: RegExp; govde: unknown; durum?: number };

function stub(yanitlar: Yanit[]) {
  const f = vi.fn(async (u: string | URL, _i?: RequestInit) => {
    const y = yanitlar.find((x) => x.url.test(String(u)));
    const durum = y?.durum ?? 200;
    return { ok: durum < 400, status: durum, statusText: '', text: async () => JSON.stringify(y?.govde ?? {}) } as Response;
  });
  vi.stubGlobal('fetch', f);
  return f;
}

afterEach(() => vi.unstubAllGlobals());

describe('omurga yardımcıları', () => {
  it('koşu sayacı önceki karardan bu karara kadar adımları sayar', () => {
    expect(kosuOzeti(omurga())).toEqual({ karar: { id: 'karar_a', ad: 'Karar A: hikâye, look ve kimlikler' }, biten: 3, toplam: 5 });
  });

  it('ekran numarası şerit kimliğine, kararlar kapılara gider', () => {
    const o = omurga();
    expect(seritHedefi(o, 'look_oneri')).toBe('senaryo');
    expect(seritHedefi(o, 'sureklilik')).toBe('sureklilik');
    expect(seritHedefi(o, 'k1')).toBe('kilit-1');
    expect(seritHedefi(o, 'yok')).toBeNull();
  });

  it('bekleyen karar yalnız onay bekleyen ya da bayat karardır', () => {
    expect(bekleyenKarar(omurga())).toBeNull();
    expect(bekleyenKarar(KARAR_HAZIR)?.id).toBe('karar_a');
  });

  it('sırası gelmemiş karar gösterilmez (Karar A bekliyorken K1 onay bekliyor olsa bile)', () => {
    const o = omurga({}, [
      adim('sureklilik', 4, 'kaldi'),
      adim('karar_a', null, 'bekliyor', { tur: 'karar', karar: null }),
      adim('k1', null, 'onay_bekliyor', { tur: 'karar' }),
    ]);
    expect(bekleyenKarar(o)).toBeNull();
  });

  it('dönüş seçenekleri karara bağlı adımlardır', () => {
    expect(donusSecenekleri(omurga(), 'karar_a').map((s) => s.id)).toEqual(['sinopsis', 'look_oneri', 'sureklilik', 'baglanti']);
  });
});

describe('OmurgaPaneli', () => {
  it('sayacı ve kalan adımı gösterir; önerilen düzeltme hedef şeride götürür', async () => {
    stub([{ url: /\/adimlar$/, govde: omurga() }, { url: /kayitsiz-oneriler$/, govde: { oneriler: [] } }]);
    const git = vi.fn();
    render(<OmurgaPaneli slug="f" onGit={git} />);
    expect(await screen.findByText(/3\/5 adım hazır/)).toBeTruthy();
    expect(screen.getByText(/amat çift kayıt/)).toBeTruthy();
    await userEvent.click(screen.getByRole('button', { name: /Önerilen düzeltme: Kimlikleri birleştir/ }));
    expect(git).toHaveBeenCalledWith('sureklilik');
    expect(screen.queryByRole('button', { name: /Beğendim, onayla/ })).toBeNull();
  });

  it('Karar A sözsüz verilemez; sözle POST edilir ve sayfa tazelenir', async () => {
    const f = stub([{ url: /kararlar\/karar_a$/, govde: { ...KARAR_HAZIR, adimlar: [] } },
      { url: /\/adimlar$/, govde: KARAR_HAZIR }, { url: /kayitsiz-oneriler$/, govde: { oneriler: [] } }]);
    const degisti = vi.fn();
    render(<OmurgaPaneli slug="f" onGit={() => undefined} onDegisti={degisti} />);
    const dugme = await screen.findByRole('button', { name: 'Beğendim, onayla' });
    expect((dugme as HTMLButtonElement).disabled).toBe(true);
    await userEvent.type(screen.getByLabelText(/Sözünüz/), 'Hikâye tamam.');
    await userEvent.click(dugme);
    await waitFor(() => expect(degisti).toHaveBeenCalled());
    const cagri = f.mock.calls.find((c) => /kararlar\/karar_a$/.test(String(c[0])));
    expect(cagri?.[1]?.method).toBe('POST');
    expect(JSON.parse(String(cagri?.[1]?.body))).toEqual({ note: 'Hikâye tamam.' });
  });

  it('karar kaydedilemezse hata söylenir, söz kaybolmaz', async () => {
    stub([{ url: /kararlar\/karar_a$/, govde: { detail: 'kilitli' }, durum: 409 },
      { url: /\/adimlar$/, govde: KARAR_HAZIR }, { url: /kayitsiz-oneriler$/, govde: { oneriler: [] } }]);
    render(<OmurgaPaneli slug="f" onGit={() => undefined} />);
    await userEvent.type(await screen.findByLabelText(/Sözünüz/), 'Tamam');
    await userEvent.click(screen.getByRole('button', { name: 'Beğendim, onayla' }));
    expect((await screen.findByRole('alert')).textContent).toMatch(/kilitli/);
    expect((screen.getByLabelText(/Sözünüz/) as HTMLTextAreaElement).value).toBe('Tamam');
  });

  it('"Şuraya dön" seçilen adımın şeridine götürür', async () => {
    stub([{ url: /\/adimlar$/, govde: KARAR_HAZIR }, { url: /kayitsiz-oneriler$/, govde: { oneriler: [] } }]);
    const git = vi.fn();
    render(<OmurgaPaneli slug="f" onGit={git} />);
    await userEvent.selectOptions(await screen.findByRole('combobox'), 'Look önerisi');
    expect(git).toHaveBeenCalledWith('senaryo');
  });

  it('kayıtsız öneri yok sayılır', async () => {
    const f = stub([{ url: /yok-say$/, govde: { oneriler: [] } }, { url: /\/adimlar$/, govde: omurga() },
      { url: /kayitsiz-oneriler$/, govde: { oneriler: [{ tur: 'mekan', ad: 'Fırtına' }] } }]);
    render(<OmurgaPaneli slug="f" onGit={() => undefined} />);
    await userEvent.click(await screen.findByRole('button', { name: 'Yok say' }));
    const cagri = f.mock.calls.find((c) => /yok-say$/.test(String(c[0])));
    expect(JSON.parse(String(cagri?.[1]?.body))).toEqual({ ad: 'Fırtına', tur: 'mekan' });
  });

  it('film değişince eski filmin geç gelen yanıtı yeni filmin üstüne yazılmaz, söz taşınmaz', async () => {
    let gecA: (v: Response) => void = () => undefined;
    const yanitla = (govde: unknown) => ({ ok: true, status: 200, statusText: '', text: async () => JSON.stringify(govde) } as Response);
    vi.stubGlobal('fetch', vi.fn((u: string | URL) => {
      const url = String(u);
      if (url.includes('kayitsiz-oneriler')) return Promise.resolve(yanitla({ oneriler: [] }));
      if (url.includes('/projects/a/adimlar')) return new Promise<Response>((r) => { gecA = r; });
      if (url.includes('/projects/b/adimlar')) return Promise.resolve(yanitla(KARAR_HAZIR));
      return Promise.resolve(yanitla({}));
    }));
    const { rerender } = render(<OmurgaPaneli slug="a" onGit={() => undefined} />);
    rerender(<OmurgaPaneli slug="b" onGit={() => undefined} />);
    await userEvent.type(await screen.findByLabelText(/Sözünüz/), 'B için');
    gecA(yanitla(omurga()));
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.queryByText(/3\/5 adım hazır/)).toBeNull();
    expect((screen.getByLabelText(/Sözünüz/) as HTMLTextAreaElement).value).toBe('B için');
    rerender(<OmurgaPaneli slug="c" onGit={() => undefined} />);
    expect(screen.queryByLabelText(/Sözünüz/)).toBeNull();
  });

  it('yok say sürerken düğmeler kilitli (çift tık iki istek atmaz)', async () => {
    let bitir: (v: Response) => void = () => undefined;
    const yanitla = (govde: unknown) => ({ ok: true, status: 200, statusText: '', text: async () => JSON.stringify(govde) } as Response);
    const f = vi.fn((u: string | URL) => {
      const url = String(u);
      if (url.endsWith('yok-say')) return new Promise<Response>((r) => { bitir = r; });
      if (url.includes('kayitsiz-oneriler')) return Promise.resolve(yanitla({ oneriler: [{ tur: 'mekan', ad: 'Fırtına' }, { tur: 'nesne', ad: 'Dalga' }] }));
      return Promise.resolve(yanitla(omurga()));
    });
    vi.stubGlobal('fetch', f);
    render(<OmurgaPaneli slug="f" onGit={() => undefined} />);
    const [ilk] = await screen.findAllByRole('button', { name: 'Yok say' });
    await userEvent.click(ilk);
    for (const d of screen.getAllByRole('button', { name: 'Yok say' })) expect((d as HTMLButtonElement).disabled).toBe(true);
    bitir(yanitla({ oneriler: [] }));
    expect(f.mock.calls.filter((c) => String(c[0]).endsWith('yok-say'))).toHaveLength(1);
  });

  it('kip düğmesi otomatik/yönetmen arasında geçer ve tek uca yazar', async () => {
    const f = stub([{ url: /\/kip$/, govde: { ...omurga(), kip: 'yonetmen' } },
      { url: /\/adimlar$/, govde: { ...omurga(), kip: 'otomatik' } }, { url: /kayitsiz-oneriler$/, govde: { oneriler: [] } }]);
    render(<OmurgaPaneli slug="f" onGit={() => undefined} />);
    const oto = await screen.findByRole('button', { name: 'Otomatik' });
    expect(oto.getAttribute('aria-pressed')).toBe('true');
    await userEvent.click(screen.getByRole('button', { name: 'Yönetmen' }));
    const cagri = f.mock.calls.find((c) => /\/kip$/.test(String(c[0])));
    expect(JSON.parse(String(cagri?.[1]?.body))).toEqual({ kip: 'yonetmen' });
    await waitFor(() => expect(screen.getByRole('button', { name: 'Yönetmen' }).getAttribute('aria-pressed')).toBe('true'));
  });

  it('otomatik kipte bekleyen karar pilotu durdurmaz diye söylenir; yönetmen kipinde söylenmez', async () => {
    stub([{ url: /\/adimlar$/, govde: { ...KARAR_HAZIR, kip: 'otomatik' } }, { url: /kayitsiz-oneriler$/, govde: { oneriler: [] } }]);
    const { unmount } = render(<OmurgaPaneli slug="f" onGit={() => undefined} />);
    expect(await screen.findByText(/pilotu durdurmaz/)).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Beğendim, onayla' })).toBeTruthy();
    unmount();
    vi.unstubAllGlobals();
    stub([{ url: /\/adimlar$/, govde: { ...KARAR_HAZIR, kip: 'yonetmen' } }, { url: /kayitsiz-oneriler$/, govde: { oneriler: [] } }]);
    render(<OmurgaPaneli slug="f" onGit={() => undefined} />);
    await screen.findByRole('button', { name: 'Beğendim, onayla' });
    expect(screen.queryByText(/pilotu durdurmaz/)).toBeNull();
  });

  it('omurga okunamazsa çökmez, hatayı söyler', async () => {
    stub([{ url: /\/adimlar$/, govde: { detail: 'bozuk' }, durum: 500 }, { url: /kayitsiz-oneriler$/, govde: { oneriler: [] } }]);
    render(<OmurgaPaneli slug="f" onGit={() => undefined} />);
    expect((await screen.findByRole('status')).textContent).toMatch(/bozuk/);
  });

  it('biçimi bozuk yanıtta ve 404te panel gizlenir, çökmez', async () => {
    stub([{ url: /\/adimlar$/, govde: { adimlar: 'x' } }, { url: /kayitsiz-oneriler$/, govde: { oneriler: [] } }]);
    const { container, unmount } = render(<OmurgaPaneli slug="f" onGit={() => undefined} />);
    await waitFor(() => expect(container.innerHTML).toBe(''));
    unmount();
    stub([{ url: /\/adimlar$/, govde: { detail: 'Not Found' }, durum: 404 }]);
    const ikinci = render(<OmurgaPaneli slug="f" onGit={() => undefined} />);
    await new Promise((r) => setTimeout(r, 20));
    expect(ikinci.container.innerHTML).toBe('');
  });
});

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { BriefView } from './BriefView';

const BRIEF = [
  '# Brief: Test Film',
  '',
  '- Amaç (bu film ne işe yarayacak): Mimari tanıtım filmi',
  '- Süre hedefi: 30 sn',
  '- Platform ve en-boy oranı: YouTube 16:9',
  '- Gösterim bölgesi: TR',
].join('\n');

const STORY = {
  anlatim: { var: true, karakter: 18 },
  sinopsis: { durum: 'onayli', model: '', zaman: '', onay: null, karakter: 5 },
  senaryo: { durum: 'yok', sahne: 0, detayli: 0, model: '', zaman: '', onay: null, kaynak: '' },
  sinopsis_metin: 'Sinopsis metni.',
  sahneler: [],
  yeni_oneriler: [],
};

const ok = (body: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(body) }) as Response;

function stub(kapi: { brief_gate_error?: string; h3_gate_error?: string } = {}) {
  const brief = { brief_md: BRIEF, anlatim: 'Kısa bir anlatım.', content_line_count: 5, territory: ['TR'], h3_lisans_kabul: false, brief_gate_error: '', h3_gate_error: '', aspect: '16:9', ...kapi };
  const f = vi.fn(async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith('/brief') && init?.method === 'PUT') return ok({ brief: { ...brief, h3_lisans_kabul: true }, state: { aspect: '16:9' } });
    if (url.endsWith('/brief')) return ok(brief);
    if (url.includes('/look-dna')) return ok({ var: false, kilitli: false, dna: {}, sablon: {}, uyarilar: [] });
    // Kimlik var: kilitsiz ContinuityForm varsayılan olarak Karakterler'i açardı; kilit Ton ve stil'i göstermeli.
    if (url.endsWith('/continuity')) return ok({ continuity: { characters: { ali: { tr: 'Ali' } } } });
    if (url.endsWith('/cast')) return ok({ adaylar: { characters: {}, locations: {}, objects: {}, time_of_day: {} } });
    if (url.endsWith('/story')) return ok(STORY);
    if (url.includes('/models')) return ok({ roles: [], cache_only: [] });
    return ok({});
  });
  vi.stubGlobal('fetch', f);
  return f;
}

afterEach(() => { localStorage.clear(); vi.unstubAllGlobals(); });

const ortak = { slug: 'f', onMode: vi.fn(), onSaved: vi.fn(), notify: vi.fn() };

describe('BriefView gomulu kipi', () => {
  it('temel adımında sekme şeridi, başlık ve durum cümlesi yok; temel form var, değişiklik yokken Kaydet yok', async () => {
    stub();
    render(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'temel', n: 1 }} />);
    expect((await screen.findAllByLabelText(/Süre hedefi/)).length).toBeGreaterThan(0);
    expect(screen.queryByRole('tablist', { name: 'Brief bölümleri' })).toBeNull();
    expect(screen.queryByRole('heading', { name: 'Filminizi tanımlayın' })).toBeNull();
    expect(screen.queryByTestId('brief-durum')).toBeNull();
    expect(screen.queryByTestId('gomulu-kaydet')).toBeNull();
  });

  it('hikâye + senaryo isteği senaryo içeriğini gösterir; ikinci sekme şeridi yok, Kontroller altta açılır bölüm', async () => {
    stub();
    render(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'hikaye', hikaye_sekmesi: 'senaryo', n: 1 }} />);
    expect(await screen.findByRole('button', { name: 'Sahne listesini yaz' })).toBeInTheDocument();
    expect(screen.queryByRole('tablist', { name: 'Hikâye halkaları' })).toBeNull();
    expect(screen.getByText('Kontroller (bağlantı denetimi)')).toBeInTheDocument();
    expect(screen.queryByRole('tablist', { name: 'Brief bölümleri' })).toBeNull();
    expect(screen.queryByRole('textbox', { name: 'Sinopsis' })).toBeNull();
    expect(screen.queryByText('Filminizi anlattığınız metin burada düzenlenir.')).toBeNull();
    // Hikâye adımlarında bağlam dışı "Brief'i kaydet" yok.
    expect(screen.queryByTestId('gomulu-kaydet')).toBeNull();
  });

  it('mimari + rules: Ton ve stil gösterilir, ContinuityForm sekme şeridi ve Görsel dünya başlığı yok, Kaydet var', async () => {
    stub();
    render(<BriefView {...ortak} mode="mimari" gomulu acilis={{ alt: 'rules', n: 1 }} />);
    await userEvent.click(await screen.findByRole('tab', { name: 'Hiç görünmemesi gerekenler' }));
    const kural = await screen.findByText('Bu filmde hiç görünmemesi gerekenler');
    await waitFor(() => expect(kural.closest('[hidden]')).toBeNull());
    expect(screen.queryByRole('tablist', { name: 'Görsel dünya bölümleri' })).toBeNull();
    expect(screen.queryByRole('heading', { name: 'Görsel dünya' })).toBeNull();
    // Sayfanın tek kaydı (brief + süreklilik): kirli değilken pasif, değişiklikten sonra etkin ve ipucu görünür.
    const kaydet = screen.getByTestId('gomulu-kaydet');
    expect(kaydet).toHaveTextContent('Kaydet');
    expect(kaydet).toBeVisible();
    expect(kaydet).toBeDisabled();
    await userEvent.type(screen.getByPlaceholderText(/örnek: kale, mazgal/), 'kale');
    await waitFor(() => expect(kaydet).toBeEnabled());
    expect(screen.getByText('Kaydedilmemiş değişiklik var')).toBeInTheDocument();
  });

  it('kapılar (lisans) adımında kapı hatasının nedeni görünür; hata yokken ek şerit yok', async () => {
    stub({ h3_gate_error: 'H3 lisansı onaylanmadı' });
    const { unmount } = render(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'lisans', n: 1 }} />);
    expect(await screen.findByText(/Çekim kapısı kapalı: H3 lisansı onaylanmadı/)).toBeInTheDocument();
    expect(screen.queryByText('Eksikler:')).toBeNull();
    unmount();
    vi.unstubAllGlobals();
    stub();
    render(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'lisans', n: 1 }} />);
    expect(await screen.findByText('Yayın ve lisans')).toBeInTheDocument();
    expect(screen.queryByText(/Çekim kapısı kapalı/)).toBeNull();
    expect(screen.queryByText('Eksikler:')).toBeNull();
  });

  it('kapı hatası hikâye (Sinopsis) bölümünde gösterilmez: çekim kapısı K1/lisans adımına aittir', async () => {
    stub({ h3_gate_error: 'H3 lisansı onaylanmadı' });
    render(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'hikaye', hikaye_sekmesi: 'sinopsis', n: 1 }} />);
    expect(await screen.findByRole('textbox', { name: 'Sinopsis' })).toBeInTheDocument();
    expect(screen.queryByText(/Çekim kapısı kapalı/)).toBeNull();
  });

  it('aynı örnekte acilis değişince (n aynı) adım bölümü ve hikâye iç sekmesi güncellenir', async () => {
    stub();
    const { rerender } = render(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'hikaye', hikaye_sekmesi: 'sinopsis', n: 1 }} />);
    expect(await screen.findByRole('textbox', { name: 'Sinopsis' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Sahne listesini yaz' })).toBeNull();

    rerender(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'hikaye', hikaye_sekmesi: 'senaryo', n: 1 }} />);
    expect(await screen.findByRole('button', { name: 'Sahne listesini yaz' })).toBeInTheDocument();
    expect(screen.queryByRole('textbox', { name: 'Sinopsis' })).toBeNull();

    rerender(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'temel', n: 1 }} />);
    expect((await screen.findAllByLabelText(/Süre hedefi/)).length).toBeGreaterThan(0);
    expect(screen.queryByText('Yayın ve lisans')).toBeNull();

    rerender(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'lisans', n: 1 }} />);
    expect(await screen.findByText('Yayın ve lisans')).toBeInTheDocument();
    expect(screen.queryAllByLabelText(/Süre hedefi/)).toHaveLength(0);
  });

  const amac = () => screen.findByRole('textbox', { name: /^Amaç(\s*zorunlu)?$/ });
  const brifYazimlari = (f: ReturnType<typeof stub>) => f.mock.calls
    .filter(([u, i]) => String(u).endsWith('/brief') && (i as RequestInit | undefined)?.method === 'PUT')
    .map(([, i]) => JSON.parse(String((i as RequestInit).body)) as { brief_md: string; territory: string[]; h3_lisans_kabul: boolean });

  it('"Brief\'i kaydet" yalnız kaydedilmemiş değişiklik varken görünür; kaydedince kaybolur', async () => {
    stub();
    render(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'temel', n: 1 }} />);
    await userEvent.type(await amac(), ' x');
    expect(screen.getByText('Kaydedilmemiş değişiklik var')).toBeInTheDocument();
    const kaydet = screen.getByTestId('gomulu-kaydet');
    expect(kaydet).toBeEnabled();
    await userEvent.click(kaydet);
    await waitFor(() => expect(screen.queryByTestId('gomulu-kaydet')).toBeNull());
  });

  it('onKaydedici: değişiklik varken kaydedici verilir, çağrılınca PUT brief yazar ve true döner; temizken null', async () => {
    const f = stub();
    const onKaydedici = vi.fn();
    render(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'temel', n: 1 }} onKaydedici={onKaydedici} />);
    const alan = await amac();
    expect(onKaydedici).toHaveBeenLastCalledWith(null);
    await userEvent.type(alan, ' x');
    await waitFor(() => expect(onKaydedici).toHaveBeenLastCalledWith(expect.any(Function)));
    const kaydet = onKaydedici.mock.calls.at(-1)![0] as () => Promise<boolean>;
    await expect(kaydet()).resolves.toBe(true);
    expect(brifYazimlari(f)).toHaveLength(1);
    await waitFor(() => expect(onKaydedici).toHaveBeenLastCalledWith(null));
  });

  describe('H3 lisans kutusu ilk adımı kilitlemez', () => {
    it('işaretlenince yalnız lisans onayı anında yazılır (brief metni diskteki haliyle); "kaydedilmemiş" sayılmaz', async () => {
      const f = stub();
      const onKirli = vi.fn();
      const onKaydedici = vi.fn();
      render(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'lisans', n: 1 }} onKirli={onKirli} onKaydedici={onKaydedici} />);
      await screen.findByText('Yayın ve lisans');
      await userEvent.click(await screen.findByRole('checkbox', { name: /MiniMax H3 Community License/ }));
      await waitFor(() => expect(brifYazimlari(f)).toHaveLength(1));
      expect(brifYazimlari(f)[0]).toEqual({ brief_md: BRIEF, territory: ['TR'], h3_lisans_kabul: true });
      expect(screen.getByRole('checkbox', { name: /MiniMax H3 Community License/ })).toBeChecked();
      expect(screen.queryByTestId('gomulu-kaydet')).toBeNull();
      expect(screen.queryByText('Kaydedilmemiş değişiklik var')).toBeNull();
      expect(onKirli).not.toHaveBeenCalledWith(true);
      expect(onKaydedici).not.toHaveBeenCalledWith(expect.any(Function));
      await waitFor(() => expect(ortak.notify).toHaveBeenCalledWith('Lisans onayı kaydedildi.'));
    });

    it('Temel bilgilerde yarım değişiklik varken lisans kaydı o değişikliği yazmaz; Temel yine kaydedilmemiş kalır', async () => {
      const f = stub();
      const { rerender } = render(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'temel', n: 1 }} />);
      await userEvent.type(await amac(), ' yarım');
      rerender(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'lisans', n: 2 }} />);
      await userEvent.click(await screen.findByRole('checkbox', { name: /MiniMax H3 Community License/ }));
      await waitFor(() => expect(brifYazimlari(f)).toHaveLength(1));
      expect(brifYazimlari(f)[0].brief_md).toBe(BRIEF);
      rerender(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'temel', n: 3 }} />);
      expect(await amac()).toHaveValue('Mimari tanıtım filmi yarım');
      expect(screen.getByTestId('gomulu-kaydet')).toBeInTheDocument();
    });

    it('kayıt başarısızsa kutu eski haline döner ve hata bildirilir', async () => {
      const f = stub();
      const asil = f.getMockImplementation()!;
      f.mockImplementation(async (input: string | URL, init?: RequestInit) => (String(input).endsWith('/brief') && init?.method === 'PUT'
        ? ({ ok: false, status: 500, statusText: '', text: async () => JSON.stringify({ detail: 'disk dolu' }) } as Response)
        : asil(input, init)));
      render(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'lisans', n: 1 }} />);
      const kutu = await screen.findByRole('checkbox', { name: /MiniMax H3 Community License/ });
      await userEvent.click(kutu);
      await waitFor(() => expect(kutu).not.toBeChecked());
      expect(ortak.notify).toHaveBeenCalledWith(expect.stringMatching(/disk dolu/));
      expect(screen.queryByTestId('gomulu-kaydet')).toBeNull();
    });
  });

  it('gomulu yokken eski görünüm: Brief bölümleri şeridi ve başlık var', async () => {
    stub();
    render(<BriefView {...ortak} mode="brief" />);
    expect(await screen.findByRole('tablist', { name: 'Brief bölümleri' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Filminizi tanımlayın' })).toBeInTheDocument();
  });

  it('gomulu yokken mimari: Görsel dünya başlığı ve sekme şeridi var', async () => {
    stub();
    render(<BriefView {...ortak} mode="mimari" acilis={{ alt: 'rules', n: 1 }} />);
    expect(await screen.findByRole('tablist', { name: 'Görsel dünya bölümleri' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Görsel dünya' })).toBeInTheDocument();
  });
});

describe('Bölge ve lisans sekmesi', () => {
  it('gösterim bölgesi bu sekmede yazılır ve kaydedilir (başka sekmeye gitmek gerekmez)', async () => {
    const f = stub();
    render(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'lisans', n: 1 }} />);
    const kutu = await screen.findByLabelText(/Gösterim bölgesi/);
    await waitFor(() => expect((kutu as HTMLInputElement).value).toBe('TR'));
    await userEvent.clear(kutu);
    await userEvent.type(kutu, 'tr, de');
    await userEvent.click(screen.getByTestId('gomulu-kaydet'));
    await waitFor(() => {
      const put = f.mock.calls.find((c) => String(c[0]).endsWith('/brief') && c[1]?.method === 'PUT');
      expect(JSON.parse(String(put?.[1]?.body)).territory).toEqual(['TR', 'DE']);
    });
  });
});

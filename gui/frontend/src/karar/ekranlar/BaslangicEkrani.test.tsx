import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { BaslangicEkrani, briefEksikCumlesi } from './BaslangicEkrani';

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

const BRIEF = [
  '# Brief',
  '- **Amaç:** Gece filmi',
  '- **Süre hedefi:** 60 sn',
  '- **Tahmini plan sayısı:** 12',
  '- **GPU bütçesi:**',
  '- **Ton / duygu:**',
  '- **Kurgu / yönetmen tarzı:**',
  '- **Yasaklar:**',
  '- **Zorunlu içerik:** marka logosu',
  '- **Müzik:**',
  '- **Görsel Dil:** soğuk mavi',
].join('\n');

function kur({ anlatim = 'Gece treni sisli vadiden geçer.', story = {}, draft = {}, oneri = {} }: {
  anlatim?: string; story?: Record<string, unknown>; draft?: Record<string, unknown>; oneri?: Record<string, unknown>;
} = {}) {
  const fetchMock = vi.fn<typeof fetch>((input, init) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    if (url === '/api/projects/gece/brief' && method === 'GET') {
      return Promise.resolve(jsonResponse({
        slug: 'gece', brief_md: BRIEF, anlatim, content_line_count: 4, territory: ['TR'],
        h3_lisans_kabul: false, h3_gerekli: true, aspect: '16:9', fps: 24,
      }));
    }
    if (url === '/api/projects/gece/story') return Promise.resolve(jsonResponse(story));
    if (url === '/api/projects/gece/brief/draft') return Promise.resolve(jsonResponse(draft));
    if (url === '/api/projects/gece/brief/draft-from-script') return Promise.resolve(jsonResponse(oneri));
    return Promise.resolve(jsonResponse({}));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

const ekran = (saltOkunur = false) => render(
  <BaslangicEkrani slug="gece" sekme="temel" onSekme={() => {}} saltOkunur={saltOkunur} />,
);
const cagrilar = (fetchMock: ReturnType<typeof kur>, yol: string, method = 'POST') =>
  fetchMock.mock.calls.filter(([u, i]) => String(u) === yol && (i?.method ?? 'GET') === method);

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe('BaslangicEkrani · brief taslağı (1.1)', () => {
  it("anlatımdan yalnız boş alanları doldurur, 'Taslaktan' işaretler ve kaydetmez", async () => {
    const fetchMock = kur({ draft: { fields: { amac: 'Başka', ton: 'sakin', yasaklar: 'insan figürü', zorunlu: 'jenerik' } } });
    ekran();
    fireEvent.click(await screen.findByRole('button', { name: "Brief'ten Başlangıç alanlarını doldur" }));
    expect(await screen.findByText('2 alan dolduruldu; dolu alanlara dokunulmadı.')).toBeInTheDocument();
    expect(JSON.parse(String(cagrilar(fetchMock, '/api/projects/gece/brief/draft')[0][1]?.body)))
      .toEqual({ cumle: 'Gece treni sisli vadiden geçer.', kaydet: false });
    expect(screen.getByLabelText('Ton / duygu')).toHaveValue('sakin');
    expect(screen.getByLabelText('Yasaklar')).toHaveValue('insan figürü');
    expect(screen.getByLabelText('Zorunlu içerik')).toHaveValue('marka logosu');
    expect(screen.getByLabelText('Amaç')).toHaveValue('Gece filmi');
    expect(screen.getAllByText('Taslaktan')).toHaveLength(2);
    expect(cagrilar(fetchMock, '/api/projects/gece/brief', 'PUT')).toHaveLength(0);
    fireEvent.change(screen.getByLabelText('Ton / duygu'), { target: { value: 'sakin, umutlu' } });
    expect(screen.getAllByText('Taslaktan')).toHaveLength(1);
  });

  it('anlatım yoksa düğme yerine Hikâye ekranına yönlendirir; salt okunurda düğme yok', async () => {
    kur({ anlatim: '' });
    const { unmount } = ekran();
    expect(await screen.findByText(/Önce Hikâye ekranında filmi anlatın/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: "Brief'ten Başlangıç alanlarını doldur" })).toBeNull();
    unmount();
    kur();
    ekran(true);
    await screen.findByLabelText('Amaç');
    expect(screen.queryByRole('button', { name: "Brief'ten Başlangıç alanlarını doldur" })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Senaryodan ton & kurgu öner' })).toBeNull();
  });
});

describe('BaslangicEkrani · senaryodan öneri (1.2)', () => {
  const ONERI = {
    fields: { ton: 'gergin', zorunlu: 'jenerik', muzik: 'piyano' },
    dayanaklar: { ton: 'karanlık peron' },
    uyarilar: ['Senaryo kısa, öneriler sınırlı.'],
    kaynak: { hash: 'h1', zaman: '2026-12-03' },
  };

  it('çakışmada yönetmene sorar; "Mevcutları koru" elle yazılanı korur, dayanak ve uyarı gösterir', async () => {
    const fetchMock = kur({ oneri: ONERI });
    ekran();
    fireEvent.click(await screen.findByRole('button', { name: 'Senaryodan ton & kurgu öner' }));
    const pencere = await screen.findByRole('dialog', { name: 'Senaryodan gelen öneriler' });
    expect(within(pencere).getByText('marka logosu')).toBeInTheDocument();
    fireEvent.click(within(pencere).getByRole('button', { name: 'Mevcutları koru' }));
    await waitFor(() => expect(screen.getByLabelText('Ton / duygu')).toHaveValue('gergin'));
    expect(screen.getByLabelText('Müzik')).toHaveValue('piyano');
    expect(screen.getByLabelText('Zorunlu içerik')).toHaveValue('marka logosu');
    expect(screen.getByText('Dayanak: “karanlık peron”')).toBeInTheDocument();
    expect(screen.getByText('Senaryo kısa, öneriler sınırlı.')).toBeInTheDocument();
    expect(cagrilar(fetchMock, '/api/projects/gece/brief', 'PUT')).toHaveLength(0);
  });

  it('"Önerilerle değiştir" çakışan alanı da yazar', async () => {
    kur({ oneri: ONERI });
    ekran();
    fireEvent.click(await screen.findByRole('button', { name: 'Senaryodan ton & kurgu öner' }));
    fireEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Önerilerle değiştir' }));
    await waitFor(() => expect(screen.getByLabelText('Zorunlu içerik')).toHaveValue('jenerik'));
  });

  it('senaryo öneriden sonra değiştiyse güncelleme önerir', async () => {
    kur({ story: { senaryo_hash: 'h2', oneri_kaynak: { hash: 'h1', zaman: '2026-12-02' } }, oneri: ONERI });
    ekran();
    expect(await screen.findByText('Senaryo değişti, önerileri güncelle?')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Güncelle' })).toBeEnabled();
  });
});

describe('BaslangicEkrani · brief maddeleri (1.3)', () => {
  it('kurgu tarzını listeden ya da özel metinle seçtirir', async () => {
    kur();
    ekran();
    const secim = await screen.findByLabelText('Kurgu tarzı');
    fireEvent.change(secim, { target: { value: 'murch' } });
    expect(secim).toHaveValue('murch');
    expect(screen.getByRole('option', { name: 'Walter Murch (duygusal ritim)' })).toBeInTheDocument();
    fireEvent.change(secim, { target: { value: '__ozel__' } });
    fireEvent.change(screen.getByLabelText('Kurgu tarzı (özel)'), { target: { value: 'nefesli uzun planlar' } });
    expect(screen.getByLabelText('Kurgu tarzı (özel)')).toHaveValue('nefesli uzun planlar');
  });

  it('brief dosyasındaki ek satırları düzenletir, seçenek çiplerini, bağlılık notlarını ve tempo ipucunu gösterir', async () => {
    kur();
    ekran();
    const ek = await screen.findByLabelText('Görsel Dil');
    expect(ek).toHaveValue('soğuk mavi');
    fireEvent.change(ek, { target: { value: 'sıcak amber' } });
    expect(screen.getByLabelText('Görsel Dil')).toHaveValue('sıcak amber');
    fireEvent.click(within(screen.getByRole('group', { name: 'GPU bütçesi seçenekleri' })).getByRole('button', { name: '1 saat' }));
    expect(screen.getByLabelText('GPU bütçesi')).toHaveValue('1 saat');
    expect(screen.getByTestId('bagli-degil-yasak')).toBeInTheDocument();
    expect(screen.getByTestId('tempo-ipucu')).toHaveTextContent('Ortalama plan süresi 5 sn');
  });
});

describe('BaslangicEkrani · Tür seçimi (eski Studio gibi çipler)', () => {
  it('tüm türler açılır liste değil görünür çiplerdir; seçim aria-pressed ile işaretlenir, kaydetmeden yazılmaz', async () => {
    const fetchMock = kur();
    ekran();
    const grup = await screen.findByRole('group', { name: 'Tür' });
    expect(screen.queryByRole('combobox', { name: /Tür/ })).toBeNull();
    for (const t of ['Fragman', 'Kısa film', 'Reklam', 'Klip', 'Belgesel', 'Sosyal medya']) {
      expect(within(grup).getByRole('button', { name: t })).toHaveAttribute('aria-pressed', 'false');
    }
    fireEvent.click(within(grup).getByRole('button', { name: 'Reklam' }));
    expect(within(grup).getByRole('button', { name: 'Reklam' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: "Brief'i kaydet" })).toBeEnabled();
    expect(cagrilar(fetchMock, '/api/projects/gece/brief', 'PUT')).toHaveLength(0);
  });

  it('salt okunurda çipler kapalıdır', async () => {
    kur();
    ekran(true);
    const grup = await screen.findByRole('group', { name: 'Tür' });
    expect(within(grup).getByRole('button', { name: 'Reklam' })).toBeDisabled();
  });
});

describe('briefEksikCumlesi', () => {
  it('arka ucun satır sayılı cümlesini kaç temel bilginin eksik olduğunu söyleyen sade cümleye çevirir', () => {
    expect(briefEksikCumlesi('Brief eksik (1/5 satir); cekim oncesi doldurulmali.')).toBe("Brief'te 4 temel bilgi eksik; çekimden önce doldurun.");
    expect(briefEksikCumlesi('Brief eksik (4/5 satir); cekim oncesi doldurulmali.')).toBe("Brief'te 1 temel bilgi eksik; çekimden önce doldurun.");
  });

  it('beklenmeyen biçimde genel sade cümle verir', () => {
    expect(briefEksikCumlesi('baska bir sey')).toBe("Brief'te temel bilgiler eksik; çekimden önce doldurun.");
  });
});

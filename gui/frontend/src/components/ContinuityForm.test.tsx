import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ContinuityForm } from './ContinuityForm';
import { YanPanelHedefi } from './yanPanelHedefi';

function cevap(body: unknown) {
  return { ok: true, status: 200, statusText: '', text: async () => JSON.stringify(body) } as Response;
}

type Ek = { sekmeIstegi?: { tab: string; n: number }; sekmeKilitli?: boolean; gelismisPaneli?: React.ReactNode; tonPaneli?: (g: 'hepsi' | 'sol' | 'sag' | 'yok') => React.ReactNode };

function kur(continuity: object, aspectHint?: string, ek: Ek = {}) {
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
    const url = String(input);
    if (url.endsWith('/cast')) return cevap({ adaylar: { characters: {}, locations: {}, objects: {}, time_of_day: {} }, isler: [] });
    if (url.includes('/look-dna')) return cevap({ var: false, kilitli: false, dna: {}, sablon: {}, uyarilar: [] });
    return cevap({});
  }));
  render(<ContinuityForm slug="amat" text={JSON.stringify(continuity)} onChange={() => {}} notify={() => {}} hasBrief
    onGoBrief={() => {}} onSave={async () => true} onReload={async () => {}} aspectHint={aspectHint} {...ek} />);
}

afterEach(() => {
  localStorage.clear(); vi.unstubAllGlobals(); });

describe('ContinuityForm sekme düzeni', () => {
  it('sekmeler dünya ve çekim dili önce gelecek sırada', () => {
    kur({});
    const adlar = within(screen.getByRole('tablist', { name: 'Görsel dünya bölümleri' })).getAllByRole('tab').map((t) => (t.textContent || '').replace(/\d+$/, '').trim());
    expect(adlar).toEqual(['Ton ve stil', 'Karakterler', 'Mekânlar', 'Günün saatleri', 'Nesneler']);
  });

  it('boş filmde dünya ve çekim dili sekmesi açılır, kayıt varsa karakterler', () => {
    kur({});
    expect(screen.getByRole('tab', { name: /Ton ve stil/ })).toHaveAttribute('aria-selected', 'true');
  });

  it('kimlik varsa karakterler sekmesi açılır ve kullanıcı sekmeyi değiştirebilir', async () => {
    kur({ characters: { marangoz: 'a carpenter' } });
    expect(screen.getByRole('tab', { name: /Karakterler/ })).toHaveAttribute('aria-selected', 'true');
    await userEvent.click(screen.getByRole('tab', { name: /Ton ve stil/ }));
    expect(screen.getByRole('tab', { name: /Ton ve stil/ })).toHaveAttribute('aria-selected', 'true');
  });

  it('Look DNA dünya ve çekim dili sekmesinde, en-boy ipucu brief kaynaklı', async () => {
    kur({}, '21:9');
    expect(await screen.findByLabelText('Look DNA')).toBeInTheDocument();
    expect(await screen.findByPlaceholderText("21:9 (brief'ten)")).toBeInTheDocument();
  });
});

describe('ContinuityForm gömülü (akış adımı) sekme kilidi', () => {
  const sekmeAdlari = () => screen.getAllByRole('tab').map((t) => (t.textContent || '').replace(/\d+$/, '').trim());

  it('kimlik adımında (characters) şerit yalnız kimlik gruplarıyla çıkar; Mekânlar seçilince mekân ekleme formu açılır', async () => {
    kur({ characters: { marangoz: 'a carpenter' } }, undefined, { sekmeIstegi: { tab: 'characters', n: 1 }, sekmeKilitli: true });
    expect(screen.getByRole('tablist', { name: 'Kimlik grupları' })).toBeInTheDocument();
    expect(sekmeAdlari()).toEqual(['Karakterler', 'Mekânlar', 'Günün saatleri', 'Nesneler']);
    expect(screen.getByRole('tab', { name: /Karakterler/ })).toHaveAttribute('aria-selected', 'true');
    await userEvent.click(screen.getByRole('tab', { name: /Mekânlar/ }));
    expect(screen.getByRole('tab', { name: /Mekânlar/ })).toHaveAttribute('aria-selected', 'true');
    await userEvent.click(screen.getByRole('button', { name: '+ Mekân ekle' }));
    expect(screen.getByPlaceholderText('örnek: Mutfak penceresi')).toBeInTheDocument();
  });

  it('Ton ve stil adımında (rules) şerit yok, sekme kurallara kilitli', () => {
    kur({ characters: { marangoz: 'a carpenter' } }, undefined, { sekmeIstegi: { tab: 'rules', n: 1 }, sekmeKilitli: true });
    expect(screen.queryByRole('tablist', { name: /Görsel dünya bölümleri|Kimlik grupları/ })).toBeNull();
    expect(screen.getByRole('tablist', { name: 'Look bölümleri' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '+ Karakter ekle' })).toBeNull();
  });
});

describe('Look sekmeleri (kompakt düzen)', () => {
  const KURAL = { sekmeIstegi: { tab: 'rules', n: 1 }, sekmeKilitli: true };
  const ton = (g: string) => <p>ton:{g}</p>;
  const sekme = (ad: string) => screen.getByRole('tab', { name: ad });

  it('beş bölüm verilen sırada; ilk açılışta Anayasa, tek bölüm görünür ve Brief paneli sol sütunu çizer', () => {
    kur({}, undefined, { ...KURAL, tonPaneli: ton, gelismisPaneli: <p>3B panel</p> });
    const adlar = within(screen.getByRole('tablist', { name: 'Look bölümleri' })).getAllByRole('tab').map((t) => t.textContent);
    expect(adlar).toEqual(['Görsel & Anlatı Anayasası', 'Kurallar, Ses & Teslimat', 'Hiç görünmemesi gerekenler',
      'Çekim dili ve kare denetimi', 'Look DNA']);
    expect(sekme('Görsel & Anlatı Anayasası')).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByText('ton:sol')).toBeVisible();
    expect(screen.getByText('Bu filmde hiç görünmemesi gerekenler').closest('[hidden]')).not.toBeNull();
    expect(screen.queryByText('3B panel')).toBeNull();
  });

  it('sekme değişince Brief paneli aynı örnekte sütun değiştirir; gizli sekmede yazılan metin korunur', async () => {
    kur({}, undefined, { ...KURAL, tonPaneli: ton });
    await userEvent.click(sekme('Kurallar, Ses & Teslimat'));
    expect(screen.getByText('ton:sag')).toBeVisible();
    await userEvent.click(sekme('Hiç görünmemesi gerekenler'));
    expect(screen.getByText('ton:yok').closest('[hidden]')).not.toBeNull();
    const yasak = screen.getByPlaceholderText(/kale, mazgal/);
    expect(yasak.closest('[hidden]')).toBeNull();
    await userEvent.click(sekme('Look DNA'));
    expect(yasak.closest('[hidden]')).not.toBeNull();
  });

  it('3B Set paneli Look\'ta yinelenmez, yalnızca Süreklilik > 3B Set & Kat Planı sekmesinde yer alır', () => {
    kur({}, undefined, { ...KURAL, gelismisPaneli: <p>3B panel</p> });
    expect(screen.queryByRole('tab', { name: /3B set/i })).toBeNull();
    expect(screen.queryByText('3B panel')).toBeNull();
    expect(document.querySelector('.look-gelismis-kutu')).toBeNull();
  });

  it('kimlik sekmesinde (Süreklilik) 3B Set & Kat Planı en son sekme olarak görünür ve tıklandığında 3B paneli açar', async () => {
    kur({ characters: { marangoz: 'a carpenter' } }, undefined, { sekmeIstegi: { tab: 'characters', n: 1 }, sekmeKilitli: true, gelismisPaneli: <p>3B panel</p> });
    expect(document.querySelector('.look-gelismis-kutu')).toBeNull();
    const sekmeler = within(screen.getByRole('tablist', { name: 'Kimlik grupları' })).getAllByRole('tab');
    expect(sekmeler[sekmeler.length - 1]).toHaveTextContent('3B Set & Kat Planı');
    expect(screen.queryByText('3B panel')).toBeNull();
    await userEvent.click(sekmeler[sekmeler.length - 1]);
    expect(screen.getByText('3B panel')).toBeInTheDocument();
  });

  it('son açılan Look sekmesi film başına hatırlanır', async () => {
    kur({}, undefined, KURAL);
    await userEvent.click(sekme('Look DNA'));
    expect(localStorage.getItem('ff.look.sekme.amat')).toBe('dna');
  });
});

describe("Brief'ten öneri: Look'ta Yönetmen kararı yan sütununa taşınır", () => {
  const props = { slug: 'amat', onChange: () => {}, notify: () => {}, hasBrief: true, onGoBrief: () => {}, onSave: async () => true, onReload: async () => {} };
  const fetchKur = () => vi.stubGlobal('fetch', vi.fn(async () => cevap({})));

  it('yan hedef varken (Look, kurallar) öneri hedefte çizilir; uzun açıklama yerine bilgi ikonu vardır', () => {
    fetchKur();
    const hedef = document.createElement('div');
    document.body.appendChild(hedef);
    render(<YanPanelHedefi.Provider value={hedef}>
      <ContinuityForm {...props} text="{}" sekmeIstegi={{ tab: 'rules', n: 1 }} sekmeKilitli />
    </YanPanelHedefi.Provider>);
    const oneri = within(hedef).getByRole('region', { name: "Brief'ten öneri" });
    expect(within(oneri).getByRole('button', { name: "Brief'ten görsel kilit öner" })).toBeInTheDocument();
    expect(within(oneri).getByRole('button', { name: "Brief'ten öneri açıklaması" })).toBeInTheDocument();
    expect(oneri).not.toHaveTextContent('kart başına 6-10 saniye');
    hedef.remove();
  });

  it('kimlik sekmesinde (Süreklilik) hedef olsa da öneri düğmesi sekme şeridinin sağında kalır, boş kart çizilmez', () => {
    fetchKur();
    const hedef = document.createElement('div');
    document.body.appendChild(hedef);
    const { container } = render(<YanPanelHedefi.Provider value={hedef}>
      <ContinuityForm {...props} text={JSON.stringify({ characters: { a: 'x' } })} sekmeIstegi={{ tab: 'characters', n: 1 }} sekmeKilitli />
    </YanPanelHedefi.Provider>);
    expect(within(hedef).queryByRole('region', { name: "Brief'ten öneri" })).toBeNull();
    expect(within(container).queryByRole('region', { name: "Brief'ten öneri" })).toBeNull();
    const sag = container.querySelector('.sub-tabs-sag') as HTMLElement;
    expect(sag).toBeTruthy();
    expect(within(sag).getByRole('button', { name: "Brief'ten kadro & mekân öner" })).toBeInTheDocument();
    hedef.remove();
  });
});

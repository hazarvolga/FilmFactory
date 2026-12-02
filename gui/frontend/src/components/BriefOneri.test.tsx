import { render, screen, waitFor } from '@testing-library/react';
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
  '- GPU bütçesi: 1 saat',
  '- Ton / duygu: sakin',
  '- Kurgu / yönetmen tarzı:',
  '- Zorunlu içerik:',
  '- İzleyici: ben yazdım',
  '- Ses:',
  '- Müzik:',
].join('\n');

const OneriYaniti = {
  fields: { kurgu: 'murch', zorunlu: 'kahve fincanı', izleyici: 'genel izleyici', ses: 'anlatım yok', muzik: 'sakin piyano' },
  kaynak: { hash: 'yeni', zaman: 't', tur: 'senaryo' },
};

function stub(story: Record<string, unknown> = {}, oneri: unknown = OneriYaniti, oneriHata = '') {
  const cagrilar: { url: string; method: string }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    cagrilar.push({ url, method: init?.method || 'GET' });
    const cevap = (b: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(b) }) as Response;
    if (url.endsWith('/brief/draft-from-script')) {
      return oneriHata ? ({ ok: false, status: 503, text: async () => JSON.stringify({ detail: oneriHata }) }) as Response : cevap(oneri);
    }
    if (url.endsWith('/brief')) {
      return cevap({ brief_md: BRIEF, anlatim: 'Anlatım.', content_line_count: 6, territory: ['TR'], h3_lisans_kabul: true, h3_gerekli: false,
        brief_gate_error: '', h3_gate_error: '', aspect: '16:9' });
    }
    if (url.includes('/models')) return cevap({ roles: [], cache_only: [] });
    if (url.includes('/look-dna')) return cevap({ var: false, kilitli: false, dna: {}, sablon: {}, uyarilar: [] });
    if (url.endsWith('/continuity')) return cevap({ continuity: {} });
    if (url.endsWith('/story')) {
      return cevap({ anlatim: { var: true, karakter: 5 }, sinopsis: { durum: 'yok', model: '', zaman: '', onay: null, karakter: 0 },
        senaryo: { durum: 'taslak', sahne: 2, detayli: 0, model: '', zaman: '', onay: null, kaynak: '' },
        sinopsis_metin: '', sahneler: [], yeni_oneriler: [], ...story });
    }
    return cevap({});
  }));
  return cagrilar;
}

const kur = (mode: 'brief' | 'mimari' = 'mimari') => render(<BriefView slug="film" mode={mode} onMode={vi.fn()} onSaved={vi.fn()} notify={vi.fn()} />);

/** Look sekmeli: alan Anayasa ya da Kurallar, Ses & Teslimat sekmesindedir; görünmüyorsa öteki sekmeye geçilir. */
async function alan(label: string): Promise<HTMLElement> {
  for (const ad of ['Görsel & Anlatı Anayasası', 'Kurallar, Ses & Teslimat']) {
    const e = screen.queryByLabelText(label);
    if (e) return e;
    await userEvent.click(screen.getByRole('tab', { name: ad }));
  }
  return screen.getByLabelText(label);
}

/** İki yaratıcı sekmedeki "Taslaktan" işaretlerinin toplamı. */
async function taslaktanToplam(): Promise<number> {
  let n = 0;
  for (const ad of ['Görsel & Anlatı Anayasası', 'Kurallar, Ses & Teslimat']) {
    await userEvent.click(screen.getByRole('tab', { name: ad }));
    n += screen.queryAllByText('Taslaktan').length;
  }
  return n;
}

afterEach(() => {
  localStorage.clear();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('Brief sekme sırası', () => {
  it('Temel Bilgiler, Hikâye Zinciri, Yayın & Lisans: tam üç sekme, Temel Bilgiler açık', async () => {
    stub();
    kur('brief');
    await screen.findByRole('tab', { name: /Hikâye Zinciri/ });
    const sekmeler = screen.getAllByRole('tab');
    expect(sekmeler).toHaveLength(3);
    ['Temel Bilgiler', 'Hikâye Zinciri', 'Yayın & Lisans'].forEach((ad, i) => expect(sekmeler[i].textContent).toContain(ad));
    expect(sekmeler[0].getAttribute('aria-selected')).toBe('true');
    expect(screen.queryByRole('tab', { name: /Anlatım & Özet/ })).toBeNull();
  });

  it('sıradaki adım düğmeleri sırayı izler: Temel -> Hikâye Zinciri -> Yayın & Lisans', async () => {
    stub();
    kur('brief');
    await screen.findByRole('tab', { name: /Temel Bilgiler/ });
    await userEvent.click(screen.getByRole('button', { name: 'Hikâye Zinciri →' }));
    expect(screen.getByRole('tab', { name: /Hikâye Zinciri/ }).getAttribute('aria-selected')).toBe('true');
    await userEvent.click(screen.getByRole('button', { name: 'Yayın & Lisans →' }));
    expect(screen.getByRole('tab', { name: /Yayın & Lisans/ }).getAttribute('aria-selected')).toBe('true');
  });
});

describe('Senaryodan öner', () => {
  it('yalnız boş alanları doldurur, "Taslaktan" ile işaretler, yazılı alana dokunmaz ve kaydetmez', async () => {
    const cagrilar = stub();
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Ton ve stil/ }));
    await userEvent.click(screen.getByRole('button', { name: 'Senaryodan ton & kurgu öner' }));
    const dialog = await screen.findByRole('dialog');
    expect(dialog).toBeTruthy();
    await userEvent.click(screen.getByRole('button', { name: 'Mevcutları koru' }));
    await waitFor(() => expect(screen.getByLabelText('Kurgu tarzı')).toHaveAttribute('data-value', 'murch'));
    expect(await alan('Zorunlu içerik')).toHaveValue('kahve fincanı');
    expect(await alan('Ses')).toHaveValue('anlatım yok');
    expect(await alan('Müzik')).toHaveValue('sakin piyano');
    expect(await alan('İzleyici')).toHaveValue('ben yazdım');  // yönetmenin metni ezilmedi
    expect(await taslaktanToplam()).toBe(4);
    expect(cagrilar.some((c) => c.method === 'PUT' && /\/brief$/.test(c.url))).toBe(false);
  });

  it('onay verilirse dolu alanın üzerine de yazar', async () => {
    stub();
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Ton ve stil/ }));
    await userEvent.click(screen.getByRole('button', { name: 'Senaryodan ton & kurgu öner' }));
    await userEvent.click(await screen.findByRole('button', { name: 'Önerilerle değiştir' }));
    await waitFor(() => expect(screen.getByLabelText('İzleyici')).toHaveValue('genel izleyici'));
  });

  it('model kapalıysa notify ile açık Türkçe hata verir ve alanları bozmaz', async () => {
    const notify = vi.fn();
    stub({}, null, 'Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).');
    render(<BriefView slug="film" mode="mimari" onMode={vi.fn()} onSaved={vi.fn()} notify={notify} />);
    await userEvent.click(await screen.findByRole('tab', { name: /Ton ve stil/ }));
    await userEvent.click(screen.getByRole('button', { name: 'Senaryodan ton & kurgu öner' }));
    await waitFor(() => expect(notify).toHaveBeenCalledWith(expect.stringMatching(/MLX-Serve/)));
    expect(await alan('Ses')).toHaveValue('');
  });
});

describe('Bayat öneri uyarısı', () => {
  it('senaryo özeti öneri izinden farklıysa "Senaryo değişti, önerileri güncelle?" gösterir', async () => {
    stub({ senaryo_hash: 'yeni-senaryo', oneri_kaynak: { hash: 'eski', zaman: 't' } });
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Ton ve stil/ }));
    expect(await screen.findByText('Senaryo değişti, önerileri güncelle?')).toBeTruthy();
  });

  it('özetler aynıysa ya da hiç öneri üretilmediyse uyarı çıkmaz', async () => {
    stub({ senaryo_hash: 'ayni', oneri_kaynak: { hash: 'ayni', zaman: 't' } });
    const { unmount } = kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Ton ve stil/ }));
    expect(screen.queryByText(/Senaryo değişti/)).toBeNull();
    unmount();
    stub({ senaryo_hash: 'x', oneri_kaynak: null });
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Ton ve stil/ }));
    expect(screen.queryByText(/Senaryo değişti/)).toBeNull();
  });

  it('öneri üretilince uyarı kalkar', async () => {
    stub({ senaryo_hash: 'yeni', oneri_kaynak: { hash: 'eski', zaman: 't' } }, { ...OneriYaniti, kaynak: { hash: 'yeni', zaman: 't2' } });
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Ton ve stil/ }));
    await userEvent.click(await screen.findByRole('button', { name: 'Güncelle' }));
    await userEvent.click(await screen.findByRole('button', { name: 'Mevcutları koru' }));
    await waitFor(() => expect(screen.queryByText(/Senaryo değişti/)).toBeNull());
  });
});

describe('Ton ve stil: dayanak ve tek kayıt', () => {
  it('ton önerisi metinden alıntıyla gelir ve alanın altında "Dayanak" olarak gösterilir', async () => {
    stub({}, { ...OneriYaniti, fields: { ton: 'soğuk, gergin' }, dayanaklar: { ton: 'koridor buz gibiydi' }, uyarilar: ['Bir alan dayanaksız kaldı.'] });
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Ton ve stil/ }));
    await userEvent.click(screen.getByRole('button', { name: 'Senaryodan ton & kurgu öner' }));
    await userEvent.click(await screen.findByRole('button', { name: 'Önerilerle değiştir' }));
    await waitFor(() => expect(screen.getByLabelText('Ton / duygu')).toHaveValue('soğuk, gergin'));
    expect(screen.getByTestId('dayanak-ton').textContent).toContain('koridor buz gibiydi');
    expect(screen.getByText('Bir alan dayanaksız kaldı.')).toBeTruthy();
  });

  it('Görsel dünya sayfasında tek "Kaydet" vardır; ayrı "Sürekliliği kaydet" kalmadı', async () => {
    stub();
    kur();
    await screen.findByRole('tab', { name: /Ton ve stil/ });
    expect(screen.getAllByRole('button', { name: 'Kaydet' })[0].closest('.sticky-head')).not.toBeNull();
    expect(screen.queryByRole('button', { name: /Sürekliliği kaydet/ })).toBeNull();
  });
});

describe('Üretime bağlı olmayan alanlar', () => {
  it('ses, müzik, yasak, referans alanları "henüz üretime bağlı değil" der; kurgu demez', async () => {
    stub();
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Ton ve stil/ }));
    await userEvent.click(screen.getByRole('tab', { name: 'Kurallar, Ses & Teslimat' }));
    expect(await screen.findByTestId('bagli-degil-ses')).toHaveTextContent('Henüz üretime bağlı değil');
    expect(screen.getByTestId('bagli-degil-muzik')).toBeTruthy();
    await userEvent.click(screen.getByRole('tab', { name: 'Görsel & Anlatı Anayasası' }));
    expect(screen.getByTestId('bagli-degil-ton')).toHaveTextContent("'otomatik'");
    expect(screen.queryByTestId('bagli-degil-kurgu')).toBeNull();
  });
});

describe('Kaydedilmemiş değişiklik bildirimi', () => {
  it('forma yazınca onKirli(true), kapanınca onKirli(false) bildirir', async () => {
    stub();
    const onKirli = vi.fn();
    const { unmount } = render(<BriefView slug="film" mode="mimari" onMode={vi.fn()} onSaved={vi.fn()} notify={vi.fn()} onKirli={onKirli} />);
    await userEvent.click(await screen.findByRole('tab', { name: /Ton ve stil/ }));
    await userEvent.type(await alan('Ses'), 'yok');
    await waitFor(() => expect(onKirli).toHaveBeenLastCalledWith(true));
    unmount();
    expect(onKirli).toHaveBeenLastCalledWith(false);
  });
});

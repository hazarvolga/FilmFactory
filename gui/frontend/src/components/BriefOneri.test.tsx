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

const kur = () => render(<BriefView slug="film" mode="brief" onMode={vi.fn()} onSaved={vi.fn()} notify={vi.fn()} />);

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('Brief sekme sırası', () => {
  it('Temel Bilgiler, Hikâye Zinciri, Yaratıcı Ayrıntılar, Yayın & Lisans: tam dört sekme, Temel Bilgiler açık', async () => {
    stub();
    kur();
    await screen.findByRole('tab', { name: /Hikâye Zinciri/ });
    const sekmeler = screen.getAllByRole('tab');
    expect(sekmeler).toHaveLength(4);
    ['Temel Bilgiler', 'Hikâye Zinciri', 'Yaratıcı Ayrıntılar', 'Yayın & Lisans'].forEach((ad, i) => expect(sekmeler[i].textContent).toContain(ad));
    expect(sekmeler[0].getAttribute('aria-selected')).toBe('true');
    expect(screen.queryByRole('tab', { name: /Anlatım & Özet/ })).toBeNull();
  });

  it('sıradaki adım düğmeleri yeni sırayı izler: Temel -> Hikâye Zinciri -> Yaratıcı Ayrıntılar -> Yayın & Lisans', async () => {
    stub();
    kur();
    await screen.findByRole('tab', { name: /Temel Bilgiler/ });
    await userEvent.click(screen.getByRole('button', { name: 'Hikâye Zinciri →' }));
    expect(screen.getByRole('tab', { name: /Hikâye Zinciri/ }).getAttribute('aria-selected')).toBe('true');
    await userEvent.click(screen.getByRole('button', { name: 'Yaratıcı Ayrıntılar →' }));
    expect(screen.getByRole('tab', { name: /Yaratıcı Ayrıntılar/ }).getAttribute('aria-selected')).toBe('true');
    await userEvent.click(screen.getByRole('button', { name: 'Yayın & Lisans →' }));
    expect(screen.getByRole('tab', { name: /Yayın & Lisans/ }).getAttribute('aria-selected')).toBe('true');
  });
});

describe('Senaryodan öner', () => {
  it('yalnız boş alanları doldurur, "Taslaktan" ile işaretler, yazılı alana dokunmaz ve kaydetmez', async () => {
    const cagrilar = stub();
    vi.spyOn(window, 'confirm').mockReturnValue(false);
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Yaratıcı Ayrıntılar/ }));
    await userEvent.click(screen.getByRole('button', { name: 'Senaryodan öner' }));
    await waitFor(() => expect(screen.getByLabelText('Kurgu / yönetmen tarzı')).toHaveAttribute('data-value', 'murch'));
    expect(screen.getByLabelText('Zorunlu içerik')).toHaveValue('kahve fincanı');
    expect(screen.getByLabelText('Ses')).toHaveValue('anlatım yok');
    expect(screen.getByLabelText('Müzik')).toHaveValue('sakin piyano');
    expect(screen.getByLabelText('İzleyici')).toHaveValue('ben yazdım');  // yönetmenin metni ezilmedi
    expect(window.confirm).toHaveBeenCalled();
    expect(screen.getAllByText('Taslaktan').length).toBe(4);
    expect(cagrilar.some((c) => c.method === 'PUT' && /\/brief$/.test(c.url))).toBe(false);
  });

  it('onay verilirse dolu alanın üzerine de yazar', async () => {
    stub();
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Yaratıcı Ayrıntılar/ }));
    await userEvent.click(screen.getByRole('button', { name: 'Senaryodan öner' }));
    await waitFor(() => expect(screen.getByLabelText('İzleyici')).toHaveValue('genel izleyici'));
  });

  it('model kapalıysa notify ile açık Türkçe hata verir ve alanları bozmaz', async () => {
    const notify = vi.fn();
    stub({}, null, 'Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).');
    render(<BriefView slug="film" mode="brief" onMode={vi.fn()} onSaved={vi.fn()} notify={notify} />);
    await userEvent.click(await screen.findByRole('tab', { name: /Yaratıcı Ayrıntılar/ }));
    await userEvent.click(screen.getByRole('button', { name: 'Senaryodan öner' }));
    await waitFor(() => expect(notify).toHaveBeenCalledWith(expect.stringMatching(/MLX-Serve/)));
    expect(screen.getByLabelText('Ses')).toHaveValue('');
  });
});

describe('Bayat öneri uyarısı', () => {
  it('senaryo özeti öneri izinden farklıysa "Senaryo değişti, önerileri güncelle?" gösterir', async () => {
    stub({ senaryo_hash: 'yeni-senaryo', oneri_kaynak: { hash: 'eski', zaman: 't' } });
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Yaratıcı Ayrıntılar/ }));
    expect(await screen.findByText('Senaryo değişti, önerileri güncelle?')).toBeTruthy();
  });

  it('özetler aynıysa ya da hiç öneri üretilmediyse uyarı çıkmaz', async () => {
    stub({ senaryo_hash: 'ayni', oneri_kaynak: { hash: 'ayni', zaman: 't' } });
    const { unmount } = kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Yaratıcı Ayrıntılar/ }));
    expect(screen.queryByText(/Senaryo değişti/)).toBeNull();
    unmount();
    stub({ senaryo_hash: 'x', oneri_kaynak: null });
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Yaratıcı Ayrıntılar/ }));
    expect(screen.queryByText(/Senaryo değişti/)).toBeNull();
  });

  it('öneri üretilince uyarı kalkar', async () => {
    stub({ senaryo_hash: 'yeni', oneri_kaynak: { hash: 'eski', zaman: 't' } }, { ...OneriYaniti, kaynak: { hash: 'yeni', zaman: 't2' } });
    vi.spyOn(window, 'confirm').mockReturnValue(false);
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Yaratıcı Ayrıntılar/ }));
    await userEvent.click(await screen.findByRole('button', { name: 'Güncelle' }));
    await waitFor(() => expect(screen.queryByText(/Senaryo değişti/)).toBeNull());
  });
});

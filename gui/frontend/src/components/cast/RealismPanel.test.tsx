import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import type { RealismData, SkeletonInfo } from '../../lib/cast';
import { RealismPanel } from './RealismPanel';
import { secimYap } from '../../test-utils/select';

const KAYNAKLAR = ['a', 'b', 'c'].map((k, i) => ({
  dosya: `01_bible/referans/nesne/g__foto__${i + 1}.jpg`, baslik: `Galleon ${k}.jpg`, sayfa_url: 'https://commons.wikimedia.org/wiki/File:x',
  yazar: 'Y', lisans: 'Public domain', lisans_url: '', puan: 8, gerekce: 'iyi', durum: 'aday' as const,
}));

const veri = (kismi: Partial<RealismData> = {}): RealismData => ({
  kritik: false, tur: 'tasit', kritik_kaynak: 'model', kaynak_secili: null, kaynak_secim: '', kaynak_yok: '', tarif_kelime: 2,
  yapi_karti: { ogeler: [], kaynak: '' }, muhendislik: null, iskelet: null, kaynaklar: [], ...kismi,
});

/** apiFetch'in beklediği biçimde (ok + text) yanıt veren sahte fetch; her çağrıyı kaydeder. */
function sahteFetch(yanit: (url: string, init?: RequestInit) => unknown) {
  const cagrilar: { url: string; method: string; body: unknown }[] = [];
  const f = vi.fn(async (url: string, init?: RequestInit) => {
    cagrilar.push({ url, method: init?.method || 'GET', body: init?.body ? JSON.parse(String(init.body)) : undefined });
    return { ok: true, status: 200, text: async () => JSON.stringify(yanit(url, init)) } as Response;
  });
  vi.stubGlobal('fetch', f);
  return cagrilar;
}

const props = (ek: object = {}) => ({
  slug: 'film', id: 'g', busy: null, notify: vi.fn(), onChanged: vi.fn(async () => {}), onFromPhoto: vi.fn(async () => {}), ...ek,
});

describe('RealismPanel', () => {
  it('kutuyu işaretleyince sunucuya kritik:true gider (onBefore beklerken değer kaybolmaz)', async () => {
    // Kalyon canlı testi (28.11): değer await'ten sonra okunuyordu, kontrollü kutu eski haline dönünce hep false gidiyordu
    const cagrilar = sahteFetch((url, init) => (init?.method === 'PUT' ? veri({ kritik: true }) : veri()));
    const onBefore = vi.fn(() => new Promise<void>((r) => setTimeout(r, 30)));
    render(<RealismPanel {...props({ onBefore })} />);
    const kutu = await screen.findByRole('checkbox');
    await userEvent.click(kutu);
    await waitFor(() => expect(cagrilar.some((c) => c.method === 'PUT')).toBe(true));
    expect(cagrilar.find((c) => c.method === 'PUT')?.body).toEqual({ kritik: true });
    expect(onBefore).toHaveBeenCalledTimes(1);
  });

  it('"Hazırlanıyor…" yalnız tıklanan kaynak kartında görünür', async () => {
    let bekle: (v: unknown) => void = () => {};
    // seçim isteği (POST) askıda kalır: tıklanan kartın "Hazırlanıyor…" durumu gözlenir
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      if (init?.method === 'POST') await new Promise((r) => { bekle = r; });
      return { ok: true, status: 200, text: async () => JSON.stringify(veri({ kritik: true, kaynaklar: KAYNAKLAR })) } as Response;
    }));
    render(<RealismPanel {...props()} />);
    const dugmeler = await screen.findAllByRole('button', { name: 'Bunu kullan' });
    expect(dugmeler).toHaveLength(3);
    await userEvent.click(dugmeler[1]);
    await waitFor(() => expect(screen.getAllByText('Hazırlanıyor…')).toHaveLength(1));
    expect(screen.getAllByRole('button', { name: 'Bunu kullan' })).toHaveLength(2);
    bekle(null);
  });

  it('kısa tarifte uyarı gösterir, zenginleştirme önerisini onaylayınca description yazılır ve form güncellenir', async () => {
    const ONERI = 'colossal pitch-black three-masted 17th-century galleon with 58 gun ports, tall straight wooden masts and a high carved stern castle';
    const cagrilar = sahteFetch((url, init) => {
      if (url.endsWith('/enrich')) return { oneri: ONERI, kelime: 22, onceki_kelime: 2 };
      return init?.method === 'PUT' ? veri({ kritik: true, tarif_kelime: 22 }) : veri({ kritik: true });
    });
    const onApplyDescription = vi.fn();
    render(<RealismPanel {...props({ onApplyDescription })} />);
    expect(await screen.findByText(/Tarif kısa \(2 kelime\)/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Tarifi zenginleştir' }));
    const alan = await screen.findByLabelText('Önerilen tarif');
    expect(alan).toHaveValue(ONERI);
    await userEvent.click(screen.getByRole('button', { name: 'Uygula ve kaydet' }));
    await waitFor(() => expect(onApplyDescription).toHaveBeenCalledWith(ONERI));
    expect(cagrilar.find((c) => c.url.endsWith('/description'))?.body).toEqual({ en: ONERI });
  });

  it('yapı kartında eksik mühendislik alanlarını önerir; tıklayınca madde satırı ekler', async () => {
    sahteFetch(() => veri({
      kritik: true, yapi_karti: { ogeler: [{ ad: 'stern', deger: 'high stern castle' }], kaynak: 'yonetmen' },
      muhendislik: { alt_tur: 'gemi_yelkenli', ad: 'sailing ship', alanlar: [
        { id: 'masts', soru: 'number of masts', var: false }, { id: 'stern', soru: 'stern castle', var: true }] },
    }));
    render(<RealismPanel {...props()} />);
    const ekle = await screen.findByRole('button', { name: '+ masts' });
    expect(screen.queryByRole('button', { name: '+ stern' })).toBeNull();
    await userEvent.click(ekle);
    expect(screen.getAllByLabelText('Madde adı').map((i) => (i as HTMLInputElement).value)).toContain('masts');
    expect(screen.queryByRole('button', { name: '+ masts' })).toBeNull();
  });

  it('öneri düğmeleri kart kapasitesini (8) aşmaz', async () => {
    const yedi = Array.from({ length: 7 }, (_, i) => ({ ad: `m${i}`, deger: 'x' }));
    sahteFetch(() => veri({
      kritik: true, yapi_karti: { ogeler: yedi, kaynak: 'yonetmen' },
      muhendislik: { alt_tur: 'g', ad: 'sailing ship', alanlar: ['a', 'b', 'c'].map((id) => ({ id, soru: id, var: false })) },
    }));
    render(<RealismPanel {...props()} />);
    await screen.findByRole('button', { name: '+ a' });
    expect(screen.queryByRole('button', { name: '+ b' })).toBeNull();
  });

  it('değeri boş öneri satırı kaydı bozmaz: yalnız dolu satırlar gider', async () => {
    const cagrilar = sahteFetch((url, init) => (init?.method === 'PUT'
      ? veri({ kritik: true }) : veri({
        kritik: true, yapi_karti: { ogeler: [{ ad: 'stern', deger: 'high stern castle' }], kaynak: 'yonetmen' },
        muhendislik: { alt_tur: 'g', ad: 'sailing ship', alanlar: [{ id: 'masts', soru: 'masts', var: false }] },
      })));
    render(<RealismPanel {...props()} />);
    await userEvent.click(await screen.findByRole('button', { name: '+ masts' }));
    const adlar = screen.getAllByLabelText('Madde adı');
    await userEvent.type(screen.getAllByLabelText('Madde değeri')[0], ' x');
    expect(adlar).toHaveLength(2);
    await userEvent.click(screen.getByRole('button', { name: 'Kartı kaydet' }));
    await waitFor(() => expect(cagrilar.some((c) => c.method === 'PUT')).toBe(true));
    expect(cagrilar.find((c) => c.method === 'PUT')?.body).toEqual({ ogeler: [{ ad: 'stern', deger: 'high stern castle x' }] });
  });

  const ISKELET = (ek: Partial<SkeletonInfo> = {}): SkeletonInfo => ({
    aile: 'sailing ship', alt_tur: 'gemi_yelkenli', referans_yolu: 'otomatik', hazir: { ok: true, neden: '' },
    param: { direk_sayisi: 3, top_sirasi: 2, kic_fener: 3 }, sinirlar: { direk_sayisi: [2, 4], top_sirasi: [1, 3], kic_fener: [1, 5] },
    secenekler: { yelken_durumu: ['toplanmis'] }, ...ek,
  });

  it('referans yolu seçimi sunucuya yazılır', async () => {
    const cagrilar = sahteFetch((url, init) => (init?.method === 'PUT' ? veri({ kritik: true, iskelet: ISKELET({ referans_yolu: 'sahne' }) })
      : veri({ kritik: true, iskelet: ISKELET() })));
    render(<RealismPanel {...props()} />);
    const sec = await screen.findByLabelText('Referans yolu');
    await secimYap(userEvent, sec, 'sahne');
    await waitFor(() => expect(cagrilar.some((c) => c.method === 'PUT')).toBe(true));
    const put = cagrilar.find((c) => c.method === 'PUT');
    expect(put?.url).toMatch(/reference-path$/);
    expect(put?.body).toEqual({ yol: 'sahne' });
  });

  it('iskelet parametresi değişince kaydet düğmesi açılır ve değer gider', async () => {
    const cagrilar = sahteFetch((url, init) => (init?.method === 'PUT' ? veri({ kritik: true, iskelet: ISKELET() }) : veri({ kritik: true, iskelet: ISKELET() })));
    render(<RealismPanel {...props()} />);
    const kaydet = await screen.findByRole('button', { name: 'İskelet parametrelerini kaydet' });
    expect(kaydet).toBeDisabled();
    const direk = screen.getByLabelText('Direk sayısı');
    await userEvent.clear(direk);
    await userEvent.type(direk, '4');
    expect(kaydet).toBeEnabled();
    await userEvent.click(kaydet);
    await waitFor(() => expect(cagrilar.some((c) => c.method === 'PUT')).toBe(true));
    expect(cagrilar.find((c) => c.method === 'PUT')?.body).toEqual({ param: { direk_sayisi: 4, top_sirasi: 2, kic_fener: 3 } });
  });

  it('iskelet bileşenleri hazır değilken sahne karesine düşeceğini söyler', async () => {
    sahteFetch(() => veri({ kritik: true, iskelet: ISKELET({ hazir: { ok: false, neden: 'Chrome yok' } }) }));
    render(<RealismPanel {...props()} />);
    expect(await screen.findByText(/İskelet şu an kullanılamıyor \(Chrome yok\); sahne karesine düşer/)).toBeInTheDocument();
  });

  it('iskelet ailesi olmayan nesnede yol seçici çıkmaz', async () => {
    sahteFetch(() => veri({ kritik: true, iskelet: null }));
    render(<RealismPanel {...props()} />);
    await screen.findByRole('checkbox');
    expect(screen.queryByLabelText('Referans yolu')).toBeNull();
  });
});

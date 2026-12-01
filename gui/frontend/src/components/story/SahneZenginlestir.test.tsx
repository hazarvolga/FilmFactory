import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Story } from '../../lib/story';
import { ScenarioTab } from './ScenarioTab';

const sahne = (no: number, zengin: boolean) => ({ id: `s${no}`, no, baslik: `Sahne ${no}`, olay: 'Bir olay.', detay: true, zenginlestirildi: zengin, planlar: [`p${no}`], ses: { ortam: '', muzik: '', efekt: '' } });
const story = (zengin: boolean) => ({
  anlatim: { var: true, karakter: 10 }, sinopsis: { durum: 'yok', model: '', zaman: '', onay: null, karakter: 0 },
  senaryo: { durum: 'taslak', sahne: 2, detayli: 2, model: '', zaman: 'z', onay: null, kaynak: '' },
  sinopsis_metin: '', sahneler: [sahne(1, zengin), sahne(2, zengin)], yeni_oneriler: [],
}) as unknown as Story;

const ONIZLEME = {
  yazildi: false, guncellenen: [], uyarilar: ['s2: kayitli olmayan x atildi'],
  sahneler: {
    s1: { mekan: 'sokak', saat: 'gece', karakterler: ['marangoz'], nesneler: [], ses: { ortam: 'yağmur', muzik: '', efekt: '' } },
    s2: { mekan: 'sokak', saat: '', karakterler: [], nesneler: [], ses: { ortam: '', muzik: '', efekt: '' } },
  },
};

const KIMLIKLI = { continuity: { characters: { marangoz: { tr: 'marangoz' } }, locations: {}, objects: {}, time_of_day: {} } };
const KIMLIKSIZ = { continuity: { characters: {}, locations: {}, objects: {}, time_of_day: {} } };

function kur(zengin = false, yanit: (url: string, init?: RequestInit) => { ok: boolean; status?: number; body: unknown } = () => ({ ok: true, body: ONIZLEME }), kimlik: unknown = KIMLIKLI) {
  const f = vi.fn(async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith('/story/hazirlik')) return { ok: false, status: 500, statusText: '', text: async () => '{}' } as Response;
    if (url.endsWith('/continuity')) return { ok: true, status: 200, statusText: '', text: async () => JSON.stringify(kimlik) } as Response;
    const r = yanit(url, init);
    return { ok: r.ok, status: r.status ?? 200, statusText: '', text: async () => JSON.stringify(r.body) } as Response;
  });
  vi.stubGlobal('fetch', f);
  const apply = vi.fn();
  render(<ScenarioTab slug="f" story={story(zengin)} apply={apply} notify={vi.fn()} onAddEntity={vi.fn()} />);
  return { f, apply };
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('Sahne ayrıntılarını yaz (plan listesi sahneleri)', () => {
  it('zenginleştirilmemiş sahne varsa düğme görünür; hepsi tamamsa görünmez', () => {
    kur(false);
    expect(screen.getByRole('button', { name: 'Sahne ayrıntılarını yaz' })).toBeInTheDocument();
  });

  it('kayıtlı kimlik yoksa tıklamadan önce düğme pasif ve doğru yere bağlantı var', async () => {
    kur(false, undefined, KIMLIKSIZ);
    const dugme = screen.getByRole('button', { name: 'Sahne ayrıntılarını yaz' });
    await waitFor(() => expect(dugme).toBeDisabled());
    const bag = screen.getByRole('link', { name: /Önce Görsel dünya > Kadro ve mekânlar bölümünde kimlikleri kabul edin/ });
    expect(bag).toHaveAttribute('href', '#/film/f/kimlikler');
  });

  it('kayıtlı kimlik varsa düğme etkin ve bağlantı yok', async () => {
    const { f } = kur(false);
    await waitFor(() => expect(f.mock.calls.some(([u]) => String(u).endsWith('/continuity'))).toBe(true));
    expect(screen.getByRole('button', { name: 'Sahne ayrıntılarını yaz' })).toBeEnabled();
    expect(screen.queryByRole('link', { name: /Kadro ve mekânlar/ })).toBeNull();
  });

  it('hepsi zenginleştirilmişse düğme yok', () => {
    kur(true);
    expect(screen.queryByRole('button', { name: 'Sahne ayrıntılarını yaz' })).toBeNull();
  });

  it('önce önizleme: sayılar ve "dolu alanlara dokunulmaz"; onaylayınca yazar ve hikâyeyi yeniden okur', async () => {
    const { f, apply } = kur(false, (url, init) => {
      if (url.endsWith('/sahne-zenginlestir')) return { ok: true, body: JSON.parse(String(init?.body)).yaz ? { ...ONIZLEME, yazildi: true, guncellenen: ['s1', 's2'] } : ONIZLEME };
      return { ok: true, body: story(true) };
    });
    await userEvent.click(screen.getByRole('button', { name: 'Sahne ayrıntılarını yaz' }));
    expect(await screen.findByText(/2 sahne için öneri hazır/)).toBeInTheDocument();
    expect(screen.getByText(/mekân 2 · saat 1 · karakter 1 · nesne 0 · ses 1/)).toBeInTheDocument();
    expect(screen.getByText(/Dolu alanlara ve cümlenize dokunulmaz/)).toBeInTheDocument();
    expect(screen.getByText(/s2: kayitli olmayan x atildi/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Onayla ve yaz' }));
    await waitFor(() => expect(apply).toHaveBeenCalled());
    const yazma = f.mock.calls.find(([, init]) => init?.body && JSON.parse(String(init.body)).yaz === true);
    expect(yazma).toBeTruthy();
  });

  it('hata (kimlik yok) nedeniyle gösterilir, düğme tekrar kullanılabilir', async () => {
    kur(false, () => ({ ok: false, status: 422, body: { detail: 'Once kimlikleri kabul edin.' } }));
    await userEvent.click(screen.getByRole('button', { name: 'Sahne ayrıntılarını yaz' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Once kimlikleri kabul edin.');
    expect(screen.getByRole('button', { name: 'Sahne ayrıntılarını yaz' })).toBeEnabled();
  });
});

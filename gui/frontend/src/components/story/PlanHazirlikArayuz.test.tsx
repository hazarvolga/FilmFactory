import { render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Story } from '../../lib/story';
import { LinksTab } from './LinksTab';
import { ScenarioTab } from './ScenarioTab';

const plan = (id: string, ek: object = {}) => ({
  id, baslik: `${id} baslik`, sure: { sn: 4, varsayilan: true }, kimlik: { mekan: false, saat: false, kisi: false },
  isik: false, kamera: 'taslak', ses: false, niyet: false, ...ek,
});
const HAZIRLIK = {
  planlar: [plan('p1'), plan('p2', { kimlik: { mekan: true, saat: true, kisi: false }, kamera: 'belirlendi', sure: { sn: 3.75, varsayilan: false } })],
  ozet: { toplam: 2, mekan: 1, saat: 1, kisi: 0, isik: 0, ses: 0, niyet: 0, kamera_taslak: 1, sure_varsayilan: 1 },
  film_kilitleri_sablon: true,
  olcek: { sure_hedef_sn: 120, toplam_sn: 8, uyari: 'OLCEK_SAPMASI: toplam 8 sn, hedef 120 sn (-93%; en fazla %15)' },
};
const LINKS = { sayilar: { sahne: 2, plan: 2, karakter: 0, mekan: 0, saat: 0, nesne: 0 }, eksik_kayit: [], kullanilmayan: {}, planlar_sahnesiz: [], sahne_planisiz: [], sahne_sessiz: [], detaysiz: [] };

function stub() {
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
    const url = String(input);
    const govde = url.endsWith('/story/hazirlik') ? HAZIRLIK : url.endsWith('/story/baglanti') ? LINKS
      : url.endsWith('/coverage-map') ? { sahneler: [], uyarilar: [] } : url.endsWith('/plan-taslagi') ? { planlar: [], yazildi: false }
        : url.endsWith('/ses-taslagi') ? { sahne: 2, cue: 0, toplam_sn: 8, yazildi: false, uygulandi: false } : {};
    return { ok: true, status: 200, statusText: '', text: async () => JSON.stringify(govde) } as Response;
  }));
}

const sahne = (no: number, plan: string) => ({ id: `s${no}`, no, baslik: `Sahne ${no}`, olay: 'Bir olay.', detay: true, planlar: [plan], ses: { ortam: '', muzik: '', efekt: '' } });
const story = {
  anlatim: { var: true, karakter: 10 }, sinopsis: { durum: 'yok', model: '', zaman: '', onay: null, karakter: 0 },
  senaryo: { durum: 'taslak', sahne: 2, detayli: 2, model: '', zaman: 'z', onay: null, kaynak: '' },
  sinopsis_metin: '', sahneler: [sahne(1, 'p1'), sahne(2, 'p2')], yeni_oneriler: [],
} as unknown as Story;

afterEach(() => { vi.unstubAllGlobals(); });

describe('Plan hazırlığı göstergesi', () => {
  it('Sahneler sekmesi: yanıltıcı "ayrıntılı" yerine hazırlık özeti ve film kilidi uyarısı', async () => {
    stub();
    render(<ScenarioTab slug="f" story={story} apply={vi.fn()} notify={vi.fn()} onAddEntity={vi.fn()} />);
    expect(await screen.findByText(/Hazırlık: mekân 1\/2 · saat 1\/2 · ışık 0\/2/)).toBeInTheDocument();
    expect(screen.queryByText(/sahne ayrıntılı/)).toBeNull();
    expect(screen.getByText(/2\/2 sahne metni yazılı/)).toBeInTheDocument();
    expect(screen.getByText(/Film kilitleri hâlâ şablon/)).toBeInTheDocument();
  });

  it('her sahne kartında o planın durum çipleri', async () => {
    stub();
    render(<ScenarioTab slug="f" story={story} apply={vi.fn()} notify={vi.fn()} onAddEntity={vi.fn()} />);
    const kartlar = await screen.findAllByTestId('plan-cipleri');
    expect(kartlar).toHaveLength(2);
    expect(within(kartlar[0]).getByText('Mekân yok')).toBeInTheDocument();
    expect(within(kartlar[0]).getByText('4 sn varsayılan')).toBeInTheDocument();
    expect(within(kartlar[1]).getByText('Mekân')).toBeInTheDocument();
    expect(within(kartlar[1]).getByText('3,75 sn')).toBeInTheDocument();
    expect(within(kartlar[1]).getByText('Kamera belirlendi')).toBeInTheDocument();
  });

  it('Kontroller sekmesi: plan hazırlığı tablosu ve ölçek uyarısı', async () => {
    stub();
    render(<LinksTab slug="f" refreshKey="k" onAddEntity={vi.fn()} senaryoDurum="taslak" onGoContinuity={vi.fn()} notify={vi.fn()} />);
    const tablo = await screen.findByRole('table', { name: 'Plan hazırlığı' });
    expect(within(tablo).getAllByRole('row')).toHaveLength(3);
    expect(screen.getByText(/OLCEK_SAPMASI/)).toBeInTheDocument();
  });

  it('hazırlık okunamazsa eski görünüm bozulmaz', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 500, statusText: '', text: async () => '{"detail":"x"}' }) as Response));
    render(<ScenarioTab slug="f" story={story} apply={vi.fn()} notify={vi.fn()} onAddEntity={vi.fn()} />);
    expect(await screen.findByText(/2\/2 sahne metni yazılı/)).toBeInTheDocument();
    expect(screen.queryByTestId('plan-cipleri')).toBeNull();
  });
});

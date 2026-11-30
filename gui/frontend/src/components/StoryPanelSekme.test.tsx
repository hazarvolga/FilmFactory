import { render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { StoryPanel } from './StoryPanel';

function hikaye(tur: string, sahne: number) {
  return {
    anlatim: { var: true, karakter: 50 }, anlatim_tur: { tur, otomatik: true, kanit: { kelime: 1, pik_satir: 17, kimlikli: 17, slugline: 0 } },
    sinopsis: { durum: 'yok', model: '', zaman: '', onay: null, karakter: 0 },
    senaryo: { durum: 'taslak', sahne, detayli: sahne, model: '', zaman: '', onay: null, kaynak: '' },
    sinopsis_metin: '', sahneler: [], yeni_oneriler: [],
  };
}

function kur(story: unknown, istek: { tab: 'sinopsis' | 'senaryo' | 'baglanti'; n: number } | null = null) {
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
    const url = String(input);
    const links = { sayilar: { sahne: 0, plan: 0, karakter: 0, mekan: 0, saat: 0, nesne: 0 }, eksik_kayit: [], kullanilmayan: {}, planlar_sahnesiz: [], sahne_planisiz: [], sahne_sessiz: [], detaysiz: [] };
    const govde = url.endsWith('/story') ? story : url.endsWith('/story/baglanti') ? links : {};
    return { ok: true, status: 200, statusText: '', text: async () => JSON.stringify(govde) } as Response;
  }));
  render(<StoryPanel slug="a" anlatim="x" notify={vi.fn()} trigger={0} onAddEntity={vi.fn()} onGoContinuity={vi.fn()} tabIstegi={istek} />);
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('StoryPanel sekmeleri', () => {
  it('plan listesi girdisinde sekmeler Plan listesi, Sahneler ve senaryo, Kontroller; sahne varsa sahneler açılır', async () => {
    kur(hikaye('plan_listesi', 17));
    expect(await screen.findByRole('tab', { name: /Plan listesi/ })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: /Kontroller/ })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Anlatım' })).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole('tab', { name: /Sahneler ve senaryo/ })).toHaveAttribute('aria-selected', 'true'));
  });

  it('fikir girdisinde klasik adlar kalır; sahne yoksa Anlatım sekmesi açıktır', async () => {
    kur(hikaye('fikir', 0));
    expect(await screen.findByRole('tab', { name: 'Anlatım' })).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByRole('tab', { name: 'Sinopsis' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: /Senaryo/ })).toBeInTheDocument();
  });

  it('dışarıdan sekme isteği sekmeyi değiştirir', async () => {
    kur(hikaye('fikir', 0), { tab: 'baglanti', n: 1 });
    await waitFor(() => expect(screen.getByRole('tab', { name: /Kontroller/ })).toHaveAttribute('aria-selected', 'true'));
  });
});

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { LinksTab } from './LinksTab';

const SAHNELER = Array.from({ length: 17 }, (_, i) => `s${String(i + 1).padStart(2, '0')}`);
const LINKS = {
  sayilar: { sahne: 17, plan: 17, karakter: 0, mekan: 0, saat: 0, nesne: 0 },
  eksik_kayit: [], kullanilmayan: {}, planlar_sahnesiz: [], sahne_planisiz: [], sahne_sessiz: SAHNELER, detaysiz: [],
};
const KAPSAMA = {
  toplam_beat: 17, ortulu_beat: 17, eksik_beat_sayisi: 0, kapsama_orani: 1, uyarilar: [],
  sahneler: SAHNELER.map((id) => ({ sahne_id: id, baslik: id, toplam_beat: 1, ortulu_beat: 1, kapsama_orani: 1, beatler: [] })),
};

function kur(onGoContinuity = vi.fn()) {
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
    const url = String(input);
    const govde = url.endsWith('/story/baglanti') ? LINKS : url.endsWith('/coverage-map') ? KAPSAMA
      : url.endsWith('/plan-taslagi') ? { planlar: [], yazildi: false } : url.endsWith('/ses-taslagi') ? { sahne: 17, cue: 0, toplam_sn: 68, yazildi: false, uygulandi: false } : {};
    return { ok: true, status: 200, statusText: '', text: async () => JSON.stringify(govde) } as Response;
  }));
  render(<LinksTab slug="a" refreshKey="k" onAddEntity={vi.fn()} senaryoDurum="taslak" onGoContinuity={onGoContinuity} notify={vi.fn()} />);
  return onGoContinuity;
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('LinksTab sadeleşmesi', () => {
  it('kimlik sayıları sıfırken nedenini açıklar ve görsel sürekliliğe yönlendirir', async () => {
    const git = kur();
    expect(await screen.findByText(/Karakter, mekân, saat ve nesne henüz tanımlı değil/)).toBeInTheDocument();
    await userEvent.click(screen.getAllByRole('button', { name: /Kadro ve mekânlar adımına geç/ })[0]);
    expect(git).toHaveBeenCalled();
  });

  it('ses notu olmayan sahneleri tek satırda özetler, düğmeleri kapalı bölümde tutar', async () => {
    kur();
    const ozet = await screen.findByText(/Ses notu olmayan sahneler: 17/);
    expect(ozet.closest('details')).not.toHaveAttribute('open');
  });

  it('kapsama tamamsa tek satır gösterir, 17 düğme kapalı bölümde', async () => {
    kur();
    const ozet = await screen.findByText(/Kapsama: 17\/17 beat \(%100\)/);
    await waitFor(() => expect(ozet.closest('details')).not.toHaveAttribute('open'));
  });
});

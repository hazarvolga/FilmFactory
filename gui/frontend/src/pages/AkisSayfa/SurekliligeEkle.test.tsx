import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { SayfaAdim } from '../../lib/akisSayfa';
import { AdimIcerigi } from './AdimIcerigi';

// Gömülü kipte "Süreklilik'e ekle" sunucuya yazar (oneri-terfi), brief örneğini kirletmez, mimari örneği yeniden okutur.
const BRIEF = '# Brief: T\n\n- Amaç (bu film ne işe yarayacak): Mimari\n- Süre hedefi: 30 sn\n- Platform ve en-boy oranı: YouTube 16:9\n- Gösterim bölgesi: TR\n- Kurgu modu: standart';
const STORY = {
  anlatim: { var: true, karakter: 18 }, sinopsis: { durum: 'onayli', model: '', zaman: '', onay: null, karakter: 10 },
  senaryo: { durum: 'taslak', sahne: 1, detayli: 1, model: '', zaman: '', onay: null, kaynak: '' },
  sinopsis_metin: 'x', sahneler: [], yeni_oneriler: [],
};
const LINKS = {
  sayilar: { sahne: 1, plan: 0, karakter: 1, mekan: 0, saat: 0, nesne: 0 },
  eksik_kayit: [{ tur: 'mekan', ad: 'Liman', neden: 'sahne 1', sahneler: [1] }],
  kullanilmayan: {}, planlar_sahnesiz: [], sahne_planisiz: [], sahne_sessiz: [], detaysiz: [],
};

function sunucu(ek: { terfiHata?: boolean } = {}) {
  const cont: Record<string, Record<string, unknown>> = { characters: { marangoz: { tr: 'Marangoz' } }, locations: {} };
  const f = vi.fn(async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    const cevap = (govde: unknown, ok = true) => ({ ok, status: ok ? 200 : 500, statusText: '', text: async () => JSON.stringify(govde) }) as Response;
    if (url.endsWith('/story/promote-suggestions')) {
      if (ek.terfiHata) return cevap({ detail: 'continuity.json kilitli' }, false);
      const govde = JSON.parse(String(init?.body)) as { adlar: string[] };
      const eklenen = govde.adlar.filter((ad) => !cont.locations[ad.toLowerCase()]);
      const atlanan = govde.adlar.filter((ad) => cont.locations[ad.toLowerCase()]).map((ad) => ({ grup: 'locations', id: ad.toLowerCase(), ad, neden: 'zaten_kayitli' }));
      for (const ad of eklenen) cont.locations = { ...cont.locations, [ad.toLowerCase()]: { tr: ad, kaynak: 'senaryo_terfi' } };
      return cevap({ eklenen: eklenen.map((ad) => ({ grup: 'locations', id: ad.toLowerCase(), ad })), atlanan, yazildi: eklenen.length > 0 });
    }
    if (url.endsWith('/brief')) return cevap({ brief_md: BRIEF, anlatim: 'x', content_line_count: 5, territory: ['TR'], h3_lisans_kabul: false, brief_gate_error: '', h3_gate_error: '', aspect: '16:9' });
    if (url.endsWith('/continuity')) return cevap({ continuity: cont });
    if (url.endsWith('/story')) return cevap(STORY);
    if (url.endsWith('/story/baglanti')) return cevap(LINKS);
    if (url.endsWith('/plan-taslagi')) return cevap({ planlar: [], yazildi: false });
    if (url.endsWith('/ses-taslagi')) return cevap({ sahne: 0, cue: 0, toplam_sn: 0, yazildi: false, uygulandi: false });
    if (url.endsWith('/coverage-map')) return cevap({ sahneler: [], uyarilar: [] });
    if (url.endsWith('/cast')) return cevap({ adaylar: { characters: {}, locations: {}, objects: {}, time_of_day: {} }, isler: [] });
    if (url.includes('/look-dna')) return cevap({ var: false, kilitli: false, dna: {}, sablon: {}, uyarilar: [] });
    if (url.includes('/models')) return cevap({ roles: [], cache_only: [] });
    return cevap({});
  });
  vi.stubGlobal('fetch', f);
  return f;
}
const terfiler = (f: ReturnType<typeof sunucu>) => f.mock.calls.filter(([u]) => String(u).endsWith('/story/promote-suggestions'));
const continuityYazimlari = (f: ReturnType<typeof sunucu>) => f.mock.calls.filter(([u, i]) => String(u).endsWith('/continuity') && (i as RequestInit | undefined)?.method === 'PUT');

const adim = (id: string, hedef: unknown): SayfaAdim => ({
  id, ad: id, aciklama: '', durum: 'bekleniyor', ozet: '', bagli_adimlar: [], sert_kapi: false, kilit: 'sirali', hedef, eylem: null, onay: null,
});
const SENARYO = adim('senaryo', { sekme: 'brief', alt: 'hikaye', hikaye_sekmesi: 'senaryo' });
const KIMLIK = adim('kimlikler', { sekme: 'mimari', alt: 'characters' });

/** FilmWorkspace gibi: kayıt bildirimi çalışma alanı sürümünü artırır (iki örnek de yeniden okur). */
function Kabuk({ adimId, notify, onEtkinKirli }: { adimId: string; notify: (m: string) => void; onEtkinKirli: (k: boolean) => void }) {
  const [tik, setTik] = useState(0);
  return (
    <AdimIcerigi slug="f" adim={adimId === 'senaryo' ? SENARYO : KIMLIK} notify={notify} refreshTick={tik} onKirli={vi.fn()}
      onEtkinKirli={onEtkinKirli} onPilotChanged={vi.fn()} onSaved={() => setTik((t) => t + 1)} />
  );
}
function kur() {
  const notify = vi.fn();
  const onEtkinKirli = vi.fn();
  const r = render(<Kabuk adimId="kimlikler" notify={notify} onEtkinKirli={onEtkinKirli} />);
  return { notify, onEtkinKirli, git: (id: string) => r.rerender(<Kabuk adimId={id} notify={notify} onEtkinKirli={onEtkinKirli} />) };
}
const mekanSekmesi = () => screen.findByRole('tab', { name: /Mekânlar/ });
const ekle = async () => {
  await userEvent.click(await screen.findByText('Kontroller (bağlantı denetimi)'));
  await userEvent.click(await screen.findByRole('button', { name: "Süreklilik'e ekle" }));
};

afterEach(() => { vi.unstubAllGlobals(); });

describe("Gömülü kipte \"Süreklilik'e ekle\"", () => {
  it('tek yazım (terfi) yapar, brief örneği kirlenmez, temiz mimari örneği yeni mekânı gösterir', async () => {
    const f = sunucu();
    const { notify, onEtkinKirli, git } = kur();
    await mekanSekmesi();
    git('senaryo');
    await ekle();
    await waitFor(() => expect(notify).toHaveBeenCalledWith(expect.stringContaining("Liman süreklilik'e eklendi")));
    expect(terfiler(f)).toHaveLength(1);
    expect(JSON.parse(String(terfiler(f)[0][1]?.body))).toEqual({ adlar: ['Liman'] });
    expect(continuityYazimlari(f)).toHaveLength(0);
    expect(onEtkinKirli).toHaveBeenLastCalledWith(false);
    git('kimlikler');
    await waitFor(async () => expect(await mekanSekmesi()).toHaveTextContent('1'));
  });

  it('kirli mimari örneği yazılmamış eklemesini korur (sunucu verisi üstüne yazılmaz)', async () => {
    sunucu();
    const { notify, git } = kur();
    await userEvent.click(await mekanSekmesi());
    await userEvent.click(screen.getByRole('button', { name: '+ Mekân ekle' }));
    await userEvent.type(screen.getByRole('textbox', { name: 'Ad' }), 'Ada');
    await userEvent.click(screen.getByRole('button', { name: 'Ekle' }));
    git('senaryo');
    await ekle();
    await waitFor(() => expect(notify).toHaveBeenCalledWith(expect.stringContaining("Liman süreklilik'e eklendi")));
    git('kimlikler');
    await userEvent.click(await mekanSekmesi());
    expect((await screen.findAllByText(/Ada/)).length).toBeGreaterThan(0);
    expect(await mekanSekmesi()).toHaveTextContent('1');
  });

  it('zaten kayıtlı öğe ikinci kez yazılmaz ve bunu söyler', async () => {
    const f = sunucu();
    const { notify, git } = kur();
    git('senaryo');
    await ekle();
    await waitFor(() => expect(terfiler(f)).toHaveLength(1));
    await userEvent.click(await screen.findByRole('button', { name: "Süreklilik'e ekle" }));
    await waitFor(() => expect(notify).toHaveBeenCalledWith(expect.stringContaining('zaten süreklilikte kayıtlı')));
  });

  it('hata nedenini gösterir, form kirlenmez', async () => {
    sunucu({ terfiHata: true });
    const { notify, onEtkinKirli, git } = kur();
    git('senaryo');
    await ekle();
    await waitFor(() => expect(notify).toHaveBeenCalledWith(expect.stringContaining('continuity.json kilitli')));
    expect(onEtkinKirli).toHaveBeenLastCalledWith(false);
  });
});

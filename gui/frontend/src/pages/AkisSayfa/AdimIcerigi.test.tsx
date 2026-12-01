import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { SayfaAdim } from '../../lib/akisSayfa';
import { AdimIcerigi, hedefCozumle } from './AdimIcerigi';

const BRIEF = '# Brief: T\n\n- Amaç (bu film ne işe yarayacak): Mimari\n- Süre hedefi: 30 sn\n- Platform ve en-boy oranı: YouTube 16:9\n- Gösterim bölgesi: TR\n- Kurgu modu: standart';

function stubApi() {
  const f = vi.fn(async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    const kayit = init?.method === 'PUT' && url.endsWith('/brief');
    const govde = kayit ? { brief: { brief_gate_error: '', h3_gate_error: '' }, state: { aspect: '16:9' } }
      : url.endsWith('/brief')
      ? { brief_md: BRIEF, anlatim: '', content_line_count: 5, territory: ['TR'], h3_lisans_kabul: false, brief_gate_error: '', h3_gate_error: '', aspect: '16:9' }
      : url.endsWith('/story') ? {
        anlatim: { var: true, karakter: 18 }, sinopsis: { durum: 'yok', model: '', zaman: '', onay: null, karakter: 0 },
        senaryo: { durum: 'yok', sahne: 0, detayli: 0, model: '', zaman: '', onay: null, kaynak: '' },
        sinopsis_metin: '', sahneler: [], yeni_oneriler: [],
      }
      : url.endsWith('/continuity') ? { continuity: {} }
        : url.includes('/look-dna') ? { var: false, kilitli: false, dna: {}, sablon: {}, uyarilar: [] }
          : url.includes('/models') ? { roles: [], cache_only: [] }
            : {};
    return { ok: true, status: 200, text: async () => JSON.stringify(govde) } as Response;
  });
  vi.stubGlobal('fetch', f);
  return f;
}
const briefGet = (f: ReturnType<typeof vi.fn>) => f.mock.calls.filter((c) => String(c[0]).endsWith('/brief') && !(c[1] as RequestInit | undefined)?.method).length;

const adim = (id: string, hedef: unknown): SayfaAdim => ({
  id, ad: id, aciklama: '', durum: 'sirada', ozet: '', bagli_adimlar: [], sert_kapi: false,
  kilit: 'sirali', hedef, eylem: null, onay: null,
});
const TEMEL = adim('temel', { sekme: 'brief', alt: 'temel' });
const KIMLIK = adim('kimlikler', { sekme: 'mimari', alt: 'cast' });
const KURAL = adim('gorsel_kurallar', { sekme: 'mimari', alt: 'rules' });

const AMAC = { name: /^Amaç(\s*zorunlu)?$/ };
const findAmac = () => screen.findByRole('textbox', AMAC);

function goster(a: SayfaAdim, notify = vi.fn()) {
  const props = { slug: 'f', notify, refreshTick: 0, onKirli: vi.fn(), onPilotChanged: vi.fn(), onSaved: vi.fn() };
  const r = render(<AdimIcerigi {...props} adim={a} />);
  return { ...r, props, degistir: (b: SayfaAdim) => r.rerender(<AdimIcerigi {...props} adim={b} />) };
}
const kutu = (c: HTMLElement, k: 'brief' | 'mimari') => c.querySelector<HTMLElement>(`[data-ornek="${k}"]`);

afterEach(() => { vi.unstubAllGlobals(); });

describe('hedefCozumle', () => {
  it('geçerli hedefi çözer, gerisini reddeder', () => {
    expect(hedefCozumle({ sekme: 'brief', alt: 'temel' })).toEqual({ sekme: 'brief', alt: 'temel' });
    expect(hedefCozumle({ sekme: 'mimari', alt: 'rules', hikaye_sekmesi: 'senaryo' }))
      .toEqual({ sekme: 'mimari', alt: 'rules', hikaye_sekmesi: 'senaryo' });
    for (const k of [null, undefined, 3, 'x', {}, { sekme: 'lisans', alt: 'x' }, { sekme: 'brief' }, { sekme: 'brief', alt: '' },
      { sekme: 'brief', alt: 'temel', hikaye_sekmesi: 4 }]) expect(hedefCozumle(k)).toBeNull();
  });
});

describe('AdimIcerigi', () => {
  it('temel adımı brief, görsel kurallar mimari örneğini gösterir', async () => {
    stubApi();
    const { container, degistir } = goster(TEMEL);
    expect(kutu(container, 'brief')).not.toHaveAttribute('hidden');
    expect(kutu(container, 'mimari')).toBeNull();
    degistir(KURAL);
    expect(kutu(container, 'mimari')).not.toHaveAttribute('hidden');
    expect(kutu(container, 'brief')).toHaveAttribute('hidden');
    expect(kutu(container, 'brief')).toHaveAttribute('inert');
  });

  it('temel → kimlikler → temel: yazılan, kaydedilmemiş metin korunur', async () => {
    stubApi();
    const { degistir } = goster(TEMEL);
    const alan = await findAmac();
    await userEvent.type(alan, 'EKLENDI');
    degistir(KIMLIK);
    degistir(TEMEL);
    await waitFor(() => expect(screen.getByRole('textbox', AMAC)).toHaveValue('MimariEKLENDI'));
  });

  it('çözülemeyen hedefte yedek ileti ve eski ekran bağlantısı çıkar', () => {
    stubApi();
    goster(adim('kapilar', { sekme: 'lisans', alt: 'x' }));
    expect(screen.getByText('Bu adımın aracı bulunamadı.')).toBeInTheDocument();
  });

  it('notify yalnız görünür örnekten geçer (gizli örneğin iletisi düşer)', async () => {
    stubApi();
    const notify = vi.fn();
    const { degistir, container } = goster(TEMEL, notify);
    await userEvent.type(await findAmac(), 'x');
    const kaydet = () => kutu(container, 'brief')!.querySelector<HTMLButtonElement>('[data-testid="gomulu-kaydet"]')!;
    kaydet().click();
    await waitFor(() => expect(notify).toHaveBeenCalled()); // kontrol: görünürken geçer
    notify.mockClear();
    await userEvent.type(screen.getByRole('textbox', AMAC), 'y');
    degistir(KURAL);
    expect(kutu(container, 'brief')).toHaveAttribute('hidden');
    kaydet().click();
    await new Promise((r) => setTimeout(r, 50));
    expect(notify).not.toHaveBeenCalled();
  });

  it('örnekler arası geçiş yeniden yükleme başlatmaz (kararlı notify)', async () => {
    const f = stubApi();
    const { degistir } = goster(TEMEL);
    await findAmac();
    degistir(KURAL);
    await waitFor(() => expect(f.mock.calls.some((c) => String(c[0]).includes('/look-dna') || String(c[0]).endsWith('/continuity'))).toBe(true));
    const once = briefGet(f);
    const toplamOnce = f.mock.calls.length;
    degistir(TEMEL); degistir(KURAL); degistir(TEMEL);
    await new Promise((r) => setTimeout(r, 60));
    expect(briefGet(f)).toBe(once);
    expect(f.mock.calls.length).toBe(toplamOnce);
  });

  it('kirli bayrağı örnek başına tutulur; üst bileşene ikisinin birleşimi gider', async () => {
    stubApi();
    const { degistir, props, container } = goster(TEMEL);
    await userEvent.type(await findAmac(), 'x');
    await waitFor(() => expect(props.onKirli).toHaveBeenLastCalledWith(true));
    degistir(KURAL);
    await new Promise((r) => setTimeout(r, 40));
    expect(props.onKirli).toHaveBeenLastCalledWith(true);
    degistir(TEMEL);
    kutu(container, 'brief')!.querySelector<HTMLButtonElement>('[data-testid="gomulu-kaydet"]')!.click();
    await waitFor(() => expect(props.onKirli).toHaveBeenLastCalledWith(false));
  });
});

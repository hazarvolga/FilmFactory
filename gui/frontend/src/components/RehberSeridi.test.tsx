import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { RehberSeridi } from './RehberSeridi';

const adim = (id: string, ad: string, durum: string, hedef: object, eylem = 'Devam') =>
  ({ id, ad, grup: 'g', durum, ozet: '', neden: '', eylem, hedef, kilit_nedeni: '', bayat: false });
const AKIS = {
  film: 'f', simdi: 'gorsel_kurallar', sonra: 'kimlikler', bitti: false, ilerleme: { yapildi: 3, toplam: 8 },
  sonraki_ekran: { sekme: 'storyboard', ad: 'Niyet ve storyboard' },
  adimlar: [adim('temel', 'Temel bilgiler', 'yapildi', { sekme: 'brief', alt: 'temel' }),
    adim('anlatim', 'Anlatım', 'yapildi', { sekme: 'brief', alt: 'hikaye' }),
    adim('sahneler', 'Sahneler', 'yapildi', { sekme: 'brief', alt: 'hikaye' }),
    { ...adim('gorsel_kurallar', 'Ton ve stil', 'simdi', { sekme: 'mimari', alt: 'rules' }, 'Ton ve stili belirle'), onay: true, onay_eylem: 'Ton ve stili onayla', ozet: 'Kurallar belirlendi, onayınızı bekliyor' },
    adim('kimlikler', 'Kadro ve mekânlar', 'kilitli', { sekme: 'mimari', alt: 'characters' })],
};

function kur(govde: unknown, ok = true, props: Partial<Parameters<typeof RehberSeridi>[0]> = {}) {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok, status: ok ? 200 : 500, statusText: '', text: async () => JSON.stringify(govde) }) as Response));
  const onGit = vi.fn();
  const onTumu = vi.fn();
  render(<RehberSeridi slug="f" onGit={onGit} onTumAdimlar={onTumu} {...props} />);
  return { onGit, onTumu };
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('RehberSeridi', () => {
  it('adım sayısı, sonra, şimdi ve tek ana eylem', async () => {
    const { onGit } = kur(AKIS);
    expect(await screen.findByTestId('rehber-seridi')).toHaveTextContent('Adım 4 / 8 · Sonra: Kadro ve mekânlar');
    expect(screen.getByTestId('rehber-seridi')).toHaveTextContent('Şimdi: Ton ve stil');
    await userEvent.click(screen.getByRole('button', { name: /Ton ve stili belirle/ }));
    expect(onGit).toHaveBeenCalledWith({ sekme: 'mimari', alt: 'rules' });
  });

  it('tüm adımlar bağlantısı akış sayfasını açar', async () => {
    const { onTumu } = kur(AKIS);
    await userEvent.click(await screen.findByRole('button', { name: 'Tüm adımlar' }));
    expect(onTumu).toHaveBeenCalledTimes(1);
  });

  it('akış bitince sonraki ekrana yönlendirir', async () => {
    const bitti = { ...AKIS, simdi: null, sonra: null, bitti: true, ilerleme: { yapildi: 8, toplam: 8 } };
    const { onGit } = kur(bitti);
    await userEvent.click(await screen.findByRole('button', { name: /Niyet ve storyboard/ }));
    expect(onGit).toHaveBeenCalledWith({ sekme: 'storyboard', alt: '' });
  });

  it('okunamazsa sessizce hiçbir şey göstermez (sayfa bozulmaz)', async () => {
    kur({ detail: 'x' }, false);
    await new Promise((r) => setTimeout(r, 50));
    expect(screen.queryByTestId('rehber-seridi')).toBeNull();
  });

  it('hedef sayfadayken ana eylem sayfaya gitmek değil kararı onaylamaktır', async () => {
    const sonraki = { ...AKIS, simdi: 'kimlikler', sonra: null, ilerleme: { yapildi: 4, toplam: 8 },
      adimlar: AKIS.adimlar.map((a) => (a.id === 'gorsel_kurallar' ? { ...a, durum: 'yapildi' } : a.id === 'kimlikler' ? { ...a, durum: 'simdi', eylem: 'Kadroyu öner' } : a)) };
    const f = vi.fn(async (_u: string | URL, init?: RequestInit) => ({ ok: true, status: 200, statusText: '',
      text: async () => JSON.stringify(init?.method === 'POST' ? { onay: {}, akis: sonraki } : AKIS) }) as Response);
    vi.stubGlobal('fetch', f);
    const onOnay = vi.fn();
    const onGit = vi.fn();
    render(<RehberSeridi slug="f" stage="mimari" onGit={onGit} onTumAdimlar={vi.fn()} onOnay={onOnay} />);
    await userEvent.click(await screen.findByRole('button', { name: 'Ton ve stili onayla' }));
    expect(onGit).not.toHaveBeenCalled();
    const post = f.mock.calls.find(([, init]) => init?.method === 'POST');
    expect(post?.[0]).toBe('/api/projects/f/akis/onay');
    expect(JSON.parse(String(post?.[1]?.body))).toMatchObject({ adim: 'gorsel_kurallar' });
    expect(await screen.findByText('Şimdi: Kadro ve mekânlar')).toBeInTheDocument();
    expect(onOnay).toHaveBeenCalled();
  });

  it('kaydedilmemiş değişiklik varken onay düğmesi yoktur, "Önce kaydedin" uyarısı çıkar ve hiçbir şey gönderilmez', async () => {
    const f = vi.fn(async (_u: string | URL, _i?: RequestInit) => ({ ok: true, status: 200, statusText: '', text: async () => JSON.stringify(AKIS) }) as Response);
    vi.stubGlobal('fetch', f);
    render(<RehberSeridi slug="f" stage="mimari" onGit={vi.fn()} onTumAdimlar={vi.fn()} kirli />);
    expect(await screen.findByTestId('rehber-kirli')).toHaveTextContent('Önce kaydedin');
    expect(screen.queryByRole('button', { name: 'Ton ve stili onayla' })).toBeNull();
    expect(f.mock.calls.every(([, init]) => init?.method !== 'POST')).toBe(true);
  });

  it('şablon kurallar hâlâ şablonsa onaydan önce sorar; vazgeçilirse göndermez', async () => {
    const sablon = { ...AKIS, adimlar: AKIS.adimlar.map((a) => (a.id === 'gorsel_kurallar' ? { ...a, ozet: 'Şablon kurallar, film için belirlenmedi' } : a)) };
    const f = vi.fn(async (_u: string | URL, _i?: RequestInit) => ({ ok: true, status: 200, statusText: '', text: async () => JSON.stringify(sablon) }) as Response);
    vi.stubGlobal('fetch', f);
    vi.spyOn(window, 'confirm').mockReturnValue(false);
    render(<RehberSeridi slug="f" stage="mimari" onGit={vi.fn()} onTumAdimlar={vi.fn()} />);
    await userEvent.click(await screen.findByRole('button', { name: 'Ton ve stili onayla' }));
    expect(window.confirm).toHaveBeenCalled();
    expect(f.mock.calls.some(([, init]) => (init as RequestInit | undefined)?.method === 'POST')).toBe(false);
  });

  it('hedef sayfadayken onay istemeyen adımda ana düğme yok, açıklama var', async () => {
    const sade = { ...AKIS, simdi: 'kimlikler', sonra: null, adimlar: AKIS.adimlar.map((a) => (a.id === 'gorsel_kurallar' ? { ...a, durum: 'yapildi' } : a.id === 'kimlikler' ? { ...a, durum: 'simdi', eylem: 'Kadroyu öner' } : a)) };
    kur(sade, true, { stage: 'mimari' });
    expect(await screen.findByTestId('rehber-seridi')).toHaveTextContent('Bu sayfadasınız');
    expect(screen.queryByRole('button', { name: /Kadroyu öner/ })).toBeNull();
  });
});

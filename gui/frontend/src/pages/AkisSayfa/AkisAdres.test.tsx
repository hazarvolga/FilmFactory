import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AkisSayfaGorunumu } from './index';
import { adimaGit, baslikMetni, seciliAdim, serit } from '../../test/akis13';

// Gömülü ekranlar hafif sahteler; BriefView kendi yerel metnini tutar (yeniden bağlanırsa metin kaybolur).
const { baglanma } = vi.hoisted(() => ({ baglanma: {} as Record<string, number> }));
vi.mock('../../components/BriefView', async () => {
  const { createElement, useEffect, useState } = await import('react');
  return { BriefView: ({ mode, onKirli, onMode }: { mode: string; onKirli?: (k: boolean) => void; onMode?: (m: string) => void }) => {
    const [metin, setMetin] = useState('');
    useEffect(() => { baglanma[mode] = (baglanma[mode] ?? 0) + 1; }, [mode]);
    const hedef = mode === 'brief' ? 'mimari' : 'brief';
    return createElement('div', null,
      createElement('input', { 'aria-label': `taslak-${mode}`, value: metin, onChange: (e: { target: { value: string } }) => { setMetin(e.target.value); onKirli?.(true); } }),
      createElement('button', { type: 'button', onClick: () => onMode?.(hedef) }, `${mode}-araci-${hedef}e-gonder`));
  } };
});
vi.mock('../../components/KurguView', async () => {
  const { createElement } = await import('react');
  return { KurguView: () => createElement('div', { 'data-testid': 'arac-KurguView' }) };
});
vi.mock('../../components/StoryboardView', async () => {
  const { createElement } = await import('react');
  return { StoryboardView: () => createElement('div', { 'data-testid': 'arac-StoryboardView' }) };
});

const adim = (id: string, durum: string, sekme: string) => ({
  id, ad: `Ad ${id}`, aciklama: '', durum, ozet: '', bagli_adimlar: [], sert_kapi: false,
  kilit: 'sirali', hedef: { sekme, alt: 'temel' }, eylem: 'Devam', onay: false,
});
const SAYFA = {
  adimlar: [adim('temel', 'yapildi', 'brief'), adim('anlatim', 'yapildi', 'brief'), adim('kurallar', 'bekleniyor', 'mimari'), adim('kimlikler', 'sirada', 'mimari')],
  simdi: 'kurallar', toplam: 4, yapilan: 2, kilit: { tumu_acik: false, kayitlar: [] },
  sonraki_ekran: { sekme: 'storyboard', ad: 'Niyet ve storyboard' },
};

beforeEach(() => {
  for (const k of Object.keys(baglanma)) delete baglanma[k];
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
    const govde = String(input).endsWith('/akis-sayfa') ? SAYFA : {};
    return { ok: true, status: 200, statusText: '', text: async () => JSON.stringify(govde) } as Response;
  }));
});
afterEach(() => { vi.unstubAllGlobals(); });

const menu = serit;
/** Seçili adım: başlık satırı (13 adım + alt sekme adı). */
const seciliAd = baslikMetni;
const ciz = (adres: string, onAdres = vi.fn()) => {
  const r = render(<AkisSayfaGorunumu slug="f" adres={adres} onAdres={onAdres} />);
  return { ...r, onAdres, adresle: (yeni: string) => r.rerender(<AkisSayfaGorunumu slug="f" adres={yeni} onAdres={onAdres} />) };
};

describe('Adres → adım seçimi', () => {
  it('eski üretim sekmesi adresi o üretim adımını açar; kanonik olduğu için adres yazılmaz', async () => {
    const { onAdres } = ciz('kurgu');
    await menu();
    await waitFor(() => expect(seciliAd()).toMatch(/^8 Kurgu/));
    expect(seciliAdim()).toMatch(/^8 Kurgu/);
    expect(await screen.findByTestId('arac-KurguView')).toBeInTheDocument();
    expect(onAdres).not.toHaveBeenCalled();
  });

  it.each([['akis'], ['bilinmeyen']])('"%s" varsayılan adımı açar ve adresi geçmişe eklemeden akis2 yapar', async (adres) => {
    const { onAdres } = ciz(adres);
    await menu();
    await waitFor(() => expect(onAdres).toHaveBeenCalledWith('akis2', true));
    expect(seciliAd()).toMatch(/Ad kurallar/);
    expect(onAdres).toHaveBeenCalledTimes(1);
  });

  it('akis2 varsayılan adımı açar, adres yazılmaz', async () => {
    const { onAdres } = ciz('akis2');
    await menu();
    expect(seciliAd()).toMatch(/Ad kurallar/);
    expect(onAdres).not.toHaveBeenCalled();
  });

  it('eski hazırlık sekmesi (brief) eşleşen adımı açar ve adresi o adımın kimliğine çevirir', async () => {
    const { onAdres } = ciz('brief');
    await menu();
    await waitFor(() => expect(seciliAd()).toMatch(/^1 Başlangıç · Ad temel/));
    expect(onAdres).toHaveBeenCalledWith('temel', true);
  });
});

describe('Adım seçimi → adres', () => {
  it('menüden seçim adresi geçmişe ekleyerek yazar; aynı adres geri gelince ikinci yazım olmaz', async () => {
    const { onAdres, adresle } = ciz('akis2');
    const nav = await menu();
    await userEvent.click(within(nav).getByRole('button', { name: /^8 Kurgu/ }));
    expect(onAdres).toHaveBeenCalledWith('kurgu', false);
    adresle('kurgu');
    await adimaGit(/^3 Süreklilik/);
    expect(onAdres).toHaveBeenLastCalledWith('kimlikler', false);
    expect(onAdres).toHaveBeenCalledTimes(2);
  });

  it('geri/ileri: adres değişince seçim izler, akis2 varsayılan adıma döndürür', async () => {
    const { adresle } = ciz('akis2');
    await menu();
    adresle('storyboard');
    expect(await screen.findByTestId('arac-StoryboardView')).toBeInTheDocument();
    expect(seciliAd()).toMatch(/^4 Storyboard/);
    adresle('akis2');
    await waitFor(() => expect(seciliAd()).toMatch(/Ad kurallar/));
  });

  it('adresle adım değişince gizli bağlı brief formu yeniden bağlanmaz, yazılan metin korunur', async () => {
    const { adresle } = ciz('temel');
    await menu();
    await userEvent.type(await screen.findByLabelText('taslak-brief'), 'yarım');
    adresle('kurgu');
    expect(await screen.findByTestId('arac-KurguView')).toBeInTheDocument();
    adresle('temel');
    await waitFor(() => expect(seciliAd()).toMatch(/Ad temel/));
    expect(screen.getByLabelText('taslak-brief')).toHaveValue('yarım');
    expect(baglanma.brief).toBe(1);
  });

  it('alt sekme ve kapı değişimi (Temel → Bölge ve lisans → Anlatım → KİLİT 1 → Temel) gizli brief formunu yeniden bağlamaz', async () => {
    const kapili = { ...SAYFA, adimlar: [...SAYFA.adimlar, adim('kapilar', 'sirada', 'brief')] };
    vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
      const govde = String(input).endsWith('/akis-sayfa') ? kapili : {};
      return { ok: true, status: 200, statusText: '', text: async () => JSON.stringify(govde) } as Response;
    }));
    const { onAdres, adresle } = ciz('temel');
    await menu();
    await userEvent.type(await screen.findByLabelText('taslak-brief'), 'yarım');
    // Brief'te "Bölge ve lisans" ilk sekmedir; Anlatım artık Senaryo'nun alt sekmesidir.
    expect(screen.getAllByRole('tab').map((t) => t.textContent)).toEqual(['Bölge ve lisans', 'Ad temel']);
    await userEvent.click(screen.getByRole('tab', { name: 'Bölge ve lisans' }));
    expect(onAdres).toHaveBeenLastCalledWith('bolge', false);
    expect(screen.getByLabelText('taslak-brief')).toHaveValue('yarım');
    adresle('anlatim');
    await waitFor(() => expect(seciliAd()).toMatch(/^2 Senaryo & Look · Brief/));
    expect(screen.getByLabelText('taslak-brief')).toHaveValue('yarım');
    await adimaGit(/^K1 /);
    expect(onAdres).toHaveBeenLastCalledWith('kilit-1', false);
    expect(screen.getByLabelText('taslak-brief')).toHaveValue('yarım');
    adresle('kurgu');
    expect(await screen.findByTestId('arac-KurguView')).toBeInTheDocument();
    adresle('temel');
    await waitFor(() => expect(seciliAd()).toMatch(/Ad temel/));
    expect(screen.getByLabelText('taslak-brief')).toHaveValue('yarım');
    expect(baglanma.brief).toBe(1);
  });
});

describe('Kaydedilmemiş gömülü form onayı kilitler', () => {
  it('formda yazılınca "Onayla" kilitlenir ve neden yazılır', async () => {
    const onayli = { ...SAYFA, simdi: 'gorsel_kurallar',
      adimlar: [adim('temel', 'yapildi', 'brief'), { ...adim('gorsel_kurallar', 'bekleniyor', 'mimari'), onay: true }] };
    vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
      const govde = String(input).endsWith('/akis-sayfa') ? onayli : {};
      return { ok: true, status: 200, statusText: '', text: async () => JSON.stringify(govde) } as Response;
    }));
    ciz('akis2');
    await menu();
    expect(screen.getByRole('button', { name: 'Onayla' })).toBeEnabled();
    await userEvent.type(await screen.findByLabelText('taslak-mimari'), 'x');
    expect(screen.getByRole('button', { name: 'Onayla' })).toBeDisabled();
    expect(screen.getByTestId('onay-kirli')).toBeInTheDocument();
  });
});

describe('Gömülü araçların "Brief\'e / Görsel dünyaya git" istekleri adım seçer', () => {
  it('mimari aracından brief isteği brief adımına, brief aracından mimari isteği Kadro ve mekânlar adımına gider; adres yazılır', async () => {
    const { onAdres } = ciz('akis2');
    await menu();
    await userEvent.click(await screen.findByRole('button', { name: 'mimari-araci-briefe-gonder' }));
    await waitFor(() => expect(seciliAd()).toMatch(/Ad temel/));
    expect(onAdres).toHaveBeenLastCalledWith('temel', false);
    await userEvent.click(await screen.findByRole('button', { name: 'brief-araci-mimarie-gonder' }));
    await waitFor(() => expect(seciliAd()).toMatch(/^3 Süreklilik/));
    expect(onAdres).toHaveBeenLastCalledWith('kimlikler', false);
  });
});

describe('Onay kilidi yalnız görünen formun kirliliğine bakar', () => {
  it('gizli kalan kirli brief formu Ton ve stil onayını kilitlemez', async () => {
    const onayli = { ...SAYFA, simdi: 'gorsel_kurallar',
      adimlar: [adim('temel', 'yapildi', 'brief'), { ...adim('gorsel_kurallar', 'bekleniyor', 'mimari'), onay: true }] };
    vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
      const govde = String(input).endsWith('/akis-sayfa') ? onayli : {};
      return { ok: true, status: 200, statusText: '', text: async () => JSON.stringify(govde) } as Response;
    }));
    const { adresle } = ciz('temel');
    await menu();
    await userEvent.type(await screen.findByLabelText('taslak-brief'), 'x');
    adresle('gorsel_kurallar');
    await waitFor(() => expect(seciliAd()).toMatch(/^2 Senaryo & Look · Anayasa/));
    expect(screen.getByRole('button', { name: 'Onayla' })).toBeEnabled();
    expect(screen.queryByTestId('onay-kirli')).toBeNull();
  });
});

import { act, fireEvent, render, renderHook, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const { apiFetch, duzenleProplari, cokert } = vi.hoisted(() => ({ apiFetch: vi.fn(), duzenleProplari: [] as Record<string, unknown>[], cokert: { evet: false } }));
vi.mock('../../../api', () => ({ apiFetch }));
vi.mock('./PlanDuzenle', async () => {
  const { createElement } = await import('react');
  return { PlanDuzenle: (p: Record<string, unknown>) => { duzenleProplari.push(p); return createElement('div', { 'data-testid': 'plan-duzenle' }, 'düzenle'); } };
});
vi.mock('./planSatirlari', async (asil) => {
  const m = await asil<typeof import('./planSatirlari')>();
  return { ...m, planSatirlari: (...a: Parameters<typeof m.planSatirlari>) => { if (cokert.evet) throw new Error('bozuk veri'); return m.planSatirlari(...a); } };
});
import { dialogSahtesiKur, esc, iptalEdilemezEsc } from '../../../test/dialogSahte';

import { PlanCekmecesi } from './PlanCekmecesi';
import { KolonOnbellegiBaglami, onbellekOlustur } from '../ucKolon/kolonOnbellegi';
import { usePlanCekmecesi } from './usePlanCekmecesi';

const SB = { shots: [{ id: 'sc01_sh01', keyframe: 'k.png', engine: 'h3', purpose: 'Açılış' }, { id: 'sc01_sh02', keyframe: null, engine: 'h3' }] };

function kur(ek: Partial<Parameters<typeof PlanCekmecesi>[0]> = {}) {
  const props = {
    slug: 'f', planId: 'sc01_sh01', planlar: ['sc01_sh01', 'sc01_sh02'], refreshTick: 0,
    onKapat: vi.fn(), onGezin: vi.fn(), onAdim: vi.fn(), onCekimdeSec: vi.fn(), notify: vi.fn(), ...ek,
  };
  render(<PlanCekmecesi {...props} />);
  return props;
}

describe('PlanCekmecesi', () => {
  let sahte: ReturnType<typeof dialogSahtesiKur>;
  beforeEach(() => {
    sahte = dialogSahtesiKur();
    cokert.evet = false;
    apiFetch.mockReset();
    duzenleProplari.length = 0;
    apiFetch.mockImplementation(async (url: string) => (url.endsWith('/storyboard') ? SB : {}));
  });

  it('yerel modal dialog (showModal: üst katman, arka plan erişilmez); satırlar ve yalnız GET istekleri', async () => {
    kur();
    const d = screen.getByRole('dialog', { name: /Plan sc01_sh01/ });
    expect(d.tagName).toBe('DIALOG');
    expect(sahte.showModal).toHaveBeenCalledTimes(1);
    expect(d).toHaveAttribute('open');
    expect(d).toContainElement(document.activeElement as HTMLElement);
    expect(await screen.findByText('5 Storyboard')).toBeInTheDocument();
    for (const [, init] of apiFetch.mock.calls) expect(init).toBeUndefined();
  });

  it('Esc kapatır, ← / → gezinir', async () => {
    const p = kur();
    await userEvent.keyboard('{ArrowRight}');
    expect(p.onGezin).toHaveBeenCalledWith(1);
    await userEvent.keyboard('{ArrowLeft}');
    expect(p.onGezin).toHaveBeenCalledWith(-1);
    esc(screen.getByRole('dialog'));
    expect(p.onKapat).toHaveBeenCalledTimes(1);
  });

  it('gövde çökerse başlık ve Kapat çalışır, "Yeniden dene" görünür', async () => {
    cokert.evet = true;
    const err = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    const p = kur();
    expect(await screen.findByText(/Plan çekmecesinin içeriği açılamadı: bozuk veri/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Yeniden dene' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Kapat' }));
    expect(p.onKapat).toHaveBeenCalledTimes(1);
    esc(screen.getByRole('dialog'));
    expect(p.onKapat).toHaveBeenCalledTimes(2);
    err.mockRestore();
  });

  it('sayfa önbelleğindeki kaynaklar (aynı tazelik) yeniden çekilmez', async () => {
    const o = onbellekOlustur();
    await o.getir('f', 'storyboard', '0:0', async () => SB);
    await o.getir('f', 'dailies', '0:0', async () => ({ groups: [] }));
    const props = { slug: 'f', planId: 'sc01_sh01', planlar: ['sc01_sh01'], refreshTick: 0, onKapat: vi.fn(), onGezin: vi.fn(), onAdim: vi.fn(), onCekimdeSec: vi.fn(), notify: vi.fn() };
    render(<KolonOnbellegiBaglami.Provider value={o}><PlanCekmecesi {...props} /></KolonOnbellegiBaglami.Provider>);
    expect(await screen.findByText('5 Storyboard')).toBeInTheDocument();
    const yollar = apiFetch.mock.calls.map(([u]) => String(u));
    expect(yollar.some((u) => u.endsWith('/storyboard') || u.endsWith('/dailies'))).toBe(false);
    expect(yollar.some((u) => u.endsWith('/approvals'))).toBe(true);
  });

  it('"Plan ayrıntısını düzenle" PlanDuzenle bağlar; bu durumda Esc ve oklar çekmeceyi yönetmez', async () => {
    const p = kur();
    await userEvent.click(screen.getByRole('button', { name: 'Plan ayrıntısını düzenle' }));
    expect(screen.getByTestId('plan-duzenle')).toBeInTheDocument();
    expect(duzenleProplari.at(-1)).toMatchObject({ slug: 'f', planId: 'sc01_sh01' });
    esc(screen.getByRole('dialog'));
    await userEvent.keyboard('{ArrowRight}');
    expect(p.onKapat).not.toHaveBeenCalled();
    expect(screen.getByRole('dialog')).toContainElement(screen.getByTestId('plan-duzenle'));
    expect(p.onGezin).not.toHaveBeenCalled();
    act(() => { (duzenleProplari.at(-1)?.onKapat as () => void)(); });
    expect(screen.queryByTestId('plan-duzenle')).toBeNull();
  });

  it('dailies yüklüyken iki eksik eylemi görünür; RED onaylanınca sayfa bir kez tazelenir, çekim başlamaz', async () => {
    const DAILIES = { groups: [{ shot_id: 'sc01_sh01', selected_take: null, takes: [{ take: 't1', karar: '' }] }] };
    const PICKUP = { pickups: [], gecerli_durumlar: [], gecerli_coverage_turleri: ['insert'], gecerli_oncelikler: ['onemli'] };
    apiFetch.mockImplementation(async (url: string) => (url.endsWith('/storyboard') ? SB : url.endsWith('/dailies') ? DAILIES
      : url.endsWith('/vote') ? { dailies: DAILIES } : url.endsWith('/pickup') ? PICKUP : {}));
    const onTazele = vi.fn();
    kur({ onTazele });
    await userEvent.click(await screen.findByRole('button', { name: 'Yeniden çek' }));
    expect(screen.getByRole('button', { name: 'Ek çekim iste' })).toBeInTheDocument();
    const once = apiFetch.mock.calls.length;
    await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
    await waitFor(() => expect(onTazele).toHaveBeenCalledTimes(1));
    // Tek tazeleme sayfanındır (onTazele); çekmece kendi başına ikinci kez okumaz: yalnız oy PATCH'i gitti.
    expect(apiFetch.mock.calls.slice(once).map(([u]) => String(u))).toEqual(['/api/projects/f/dailies/t1/vote']);
    expect(apiFetch.mock.calls.some(([u]) => String(u).includes('/shoot/'))).toBe(false);
  });

  it('çekmece içindeki bildirim metni dialogun içinde görünür (pickup 422 sunucu metni)', async () => {
    const DAILIES = { groups: [{ shot_id: 'sc01_sh01', selected_take: null, takes: [{ take: 't1', karar: '' }] }] };
    const PICKUP = { pickups: [], gecerli_durumlar: [], gecerli_coverage_turleri: ['insert'], gecerli_oncelikler: ['onemli'] };
    apiFetch.mockImplementation(async (url: string, init?: RequestInit) => {
      if (init?.method === 'POST') throw new Error('gecersiz coverage_turu');
      return url.endsWith('/storyboard') ? SB : url.endsWith('/dailies') ? DAILIES : url.endsWith('/pickup') ? PICKUP : {};
    });
    const p = kur();
    await userEvent.click(await screen.findByRole('button', { name: 'Ek çekim iste' }));
    await userEvent.type(screen.getByRole('textbox', { name: 'Gerekçe' }), 'x');
    await userEvent.click(screen.getByRole('button', { name: 'Ek çekimi kuyruğa ekle' }));
    const uyari = await within(screen.getByRole('dialog')).findByRole('alert');
    expect(uyari).toHaveTextContent('gecersiz coverage_turu');
    expect(p.notify).toHaveBeenCalledWith('gecersiz coverage_turu');
    // Vazgeç ileti satırını temizler; uygulama bildirimi boş metinle çağrılmaz.
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Vazgeç' }));
    expect(within(screen.getByRole('dialog')).queryByText('gecersiz coverage_turu')).toBeNull();
    expect(p.notify).not.toHaveBeenCalledWith(null);
    expect(p.notify).toHaveBeenCalledTimes(1);
  });

  it('closedby="none"; plan ayrıntısı açıkken Esc ve iptal edilemez kapanış çekmeceyi kapatmaz, dialog yeniden açılır', async () => {
    const p = kur();
    const d = screen.getByRole('dialog');
    expect(d).toHaveAttribute('closedby', 'none');
    await userEvent.click(screen.getByRole('button', { name: 'Plan ayrıntısını düzenle' }));
    fireEvent.keyDown(d, { key: 'Escape' });
    iptalEdilemezEsc(d);
    expect(p.onKapat).not.toHaveBeenCalled();
    expect(sahte.showModal).toHaveBeenCalledTimes(2);
    expect(d).toHaveAttribute('open');
    expect(screen.getByTestId('plan-duzenle')).toBeInTheDocument();
  });

  it('plan ayrıntısı kapalıyken Esc (keydown) çekmeceyi kapatır', () => {
    const p = kur();
    fireEvent.keyDown(screen.getByRole('dialog'), { key: 'Escape' });
    expect(p.onKapat).toHaveBeenCalledTimes(1);
  });

  it('"Git" ilgili adımı seçer', async () => {
    const p = kur();
    const git = await screen.findByRole('button', { name: 'Git: 8 Dailies' });
    await userEvent.click(git);
    expect(p.onAdim).toHaveBeenCalledWith('dailies');
  });

  it('plan listede yoksa bilgi metni', async () => {
    kur({ planId: 'yok_sh9', planlar: ['yok_sh9'] });
    expect(await screen.findByText('Bu plan artık plan listesinde yok')).toBeInTheDocument();
  });
});

describe('usePlanCekmecesi', () => {
  it('kapanınca odak açan öğeye döner; sonraki planlar arasında döner', async () => {
    function Deneme() {
      const c = usePlanCekmecesi();
      const [n, setN] = useState(0);
      return (
        <>
          <button type="button" onClick={(e) => { c.ac('a', e.currentTarget); setN(n + 1); }}>aç</button>
          {c.planId && <button type="button" onClick={c.kapat}>kapat {c.planId}</button>}
        </>
      );
    }
    render(<Deneme />);
    const ac = screen.getByRole('button', { name: 'aç' });
    await userEvent.click(ac);
    const kapat = screen.getByRole('button', { name: 'kapat a' });
    kapat.focus();
    await userEvent.click(kapat);
    await waitFor(() => expect(document.activeElement).toBe(ac));

    const { result } = renderHook(() => usePlanCekmecesi());
    act(() => { result.current.ac('b', null); });
    act(() => { result.current.kapat(); result.current.kapat(); });
    expect(result.current.planId).toBeNull();
    act(() => { result.current.ac('b', null); });
    act(() => { result.current.sonraki(['a', 'b', 'c'], 1); });
    expect(result.current.planId).toBe('c');
    act(() => { result.current.sonraki(['a', 'b', 'c'], 1); });
    expect(result.current.planId).toBe('a');
    act(() => { result.current.sonraki(['a', 'b', 'c'], -1); });
    expect(result.current.planId).toBe('c');
  });
});

describe('PlanSecici', () => {
  it('etiketli seçim; plan seçilince açan alanla birlikte bildirir; plan yoksa çizilmez', async () => {
    const { PlanSecici } = await import('./PlanSecici');
    const onSec = vi.fn();
    const { rerender } = render(<PlanSecici planlar={['sc01_sh01', 'sc01_sh02']} onSec={onSec} />);
    const sec = screen.getByRole('combobox', { name: 'Plan aç' });
    await userEvent.selectOptions(sec, 'sc01_sh02');
    expect(onSec).toHaveBeenCalledWith('sc01_sh02', sec);
    rerender(<PlanSecici planlar={[]} onSec={onSec} />);
    expect(screen.queryByRole('combobox')).toBeNull();
  });
});

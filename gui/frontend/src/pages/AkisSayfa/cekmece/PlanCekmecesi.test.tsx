import { act, render, renderHook, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const { apiFetch, duzenleProplari } = vi.hoisted(() => ({ apiFetch: vi.fn(), duzenleProplari: [] as Record<string, unknown>[] }));
vi.mock('../../../api', () => ({ apiFetch }));
vi.mock('./PlanDuzenle', async () => {
  const { createElement } = await import('react');
  return { PlanDuzenle: (p: Record<string, unknown>) => { duzenleProplari.push(p); return createElement('div', { 'data-testid': 'plan-duzenle' }, 'düzenle'); } };
});

import { PlanCekmecesi } from './PlanCekmecesi';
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
  beforeEach(() => {
    apiFetch.mockReset();
    duzenleProplari.length = 0;
    apiFetch.mockImplementation(async (url: string) => (url.endsWith('/storyboard') ? SB : {}));
  });

  it('etiketli modal pencere; satırlar ve yalnız GET istekleri', async () => {
    kur();
    const d = screen.getByRole('dialog', { name: /Plan sc01_sh01/ });
    expect(d).toHaveAttribute('aria-modal', 'true');
    expect(await screen.findByText('5 Storyboard')).toBeInTheDocument();
    for (const [, init] of apiFetch.mock.calls) expect(init).toBeUndefined();
  });

  it('Esc kapatır, ← / → gezinir', async () => {
    const p = kur();
    await userEvent.keyboard('{ArrowRight}');
    expect(p.onGezin).toHaveBeenCalledWith(1);
    await userEvent.keyboard('{ArrowLeft}');
    expect(p.onGezin).toHaveBeenCalledWith(-1);
    await userEvent.keyboard('{Escape}');
    expect(p.onKapat).toHaveBeenCalledTimes(1);
  });

  it('"Çekim\'de seç" planı seçtirir, hiçbir yazma isteği gitmez', async () => {
    const p = kur();
    await userEvent.click(screen.getByRole('button', { name: "Çekim'de seç" }));
    expect(p.onCekimdeSec).toHaveBeenCalledWith('sc01_sh01');
    expect(apiFetch.mock.calls.filter(([, i]) => i?.method && i.method !== 'GET')).toHaveLength(0);
  });

  it('"Plan ayrıntısını düzenle" PlanDuzenle bağlar; bu durumda Esc ve oklar çekmeceyi yönetmez', async () => {
    const p = kur();
    await userEvent.click(screen.getByRole('button', { name: 'Plan ayrıntısını düzenle' }));
    expect(screen.getByTestId('plan-duzenle')).toBeInTheDocument();
    expect(duzenleProplari.at(-1)).toMatchObject({ slug: 'f', planId: 'sc01_sh01' });
    await userEvent.keyboard('{Escape}{ArrowRight}');
    expect(p.onKapat).not.toHaveBeenCalled();
    expect(p.onGezin).not.toHaveBeenCalled();
    act(() => { (duzenleProplari.at(-1)?.onKapat as () => void)(); });
    expect(screen.queryByTestId('plan-duzenle')).toBeNull();
  });

  it('"Git" ilgili adımı seçer', async () => {
    const p = kur();
    const git = await screen.findByRole('button', { name: 'Git: 8 Dailies' });
    await userEvent.click(git);
    expect(p.onAdim).toHaveBeenCalledWith('uretim:dailies');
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

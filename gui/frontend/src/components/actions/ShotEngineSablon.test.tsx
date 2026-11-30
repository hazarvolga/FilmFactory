import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ShotEngineControls } from './ShotEngineControls';
import { secimYap } from '../../test-utils/select';

const SB = { slug: 'f', aspect: '16:9', aspect_specs: {}, fps: 24, shots: [], boards: [], animatics: [] };

function mockFetch(fail?: { status: number; detail: string }) {
  const calls: { url: string; method: string; body: Record<string, unknown> }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL, init?: RequestInit) => {
    calls.push({ url: String(input), method: init?.method || 'GET', body: init?.body ? JSON.parse(String(init.body)) : {} });
    if (fail) {
      return { ok: false, status: fail.status, statusText: 'x', text: async () => JSON.stringify({ detail: fail.detail }) } as Response;
    }
    return { ok: true, status: 200, text: async () => JSON.stringify({ storyboard: SB }) } as Response;
  }));
  return calls;
}

function ui(props: Record<string, unknown> = {}) {
  return render(
    <ShotEngineControls
      slug="f"
      shotId="sc01_sh01"
      engine="kod"
      kodSablon="pafta"
      showTemplateSelect
      notify={vi.fn()}
      onUpdated={vi.fn()}
      {...props}
    />,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('kod şablon seçici', () => {
  it('otomatik iken etkin şablonu (otomatik) işaretler ve ipucu gösterir', async () => {
    ui({ kodSablonOtomatik: true });
    await userEvent.click(screen.getByRole('combobox', { name: 'sc01_sh01 kod şablonu' }));
    expect(screen.getByRole('option', { name: 'Bilgi kartı (otomatik)' })).toBeTruthy();
    expect(screen.getByText(/Otomatik: şablonu sistem/)).toBeTruthy();
  });

  it('açık seçimde (otomatik) etiketi yoktur ve Türkçe etiketleri listeler', async () => {
    ui({ kodSablonOtomatik: false });
    await userEvent.click(screen.getByRole('combobox', { name: 'sc01_sh01 kod şablonu' }));
    expect(screen.queryByRole('option', { name: /otomatik\)/ })).toBeNull();
    for (const l of ['Bilgi kartı', 'Başlık', 'Veri', 'Jenerik', 'Mimari 3B', 'Sahne 3B']) {
      expect(screen.getByRole('option', { name: l })).toBeTruthy();
    }
  });

  it('seçimi kod_sablon olarak meta uç noktasına yollar', async () => {
    const calls = mockFetch();
    ui({ kodSablonOtomatik: true });
    await secimYap(userEvent, screen.getByLabelText('sc01_sh01 kod şablonu'), 'sahne3d');
    await waitFor(() => expect(calls).toContainEqual({
      url: '/api/projects/f/shots/sc01_sh01/meta', method: 'PATCH', body: { kod_sablon: 'sahne3d' },
    }));
  });

  it('422 mesajını satır içinde gösterir', async () => {
    mockFetch({ status: 422, detail: 'Gecersiz kod sablonu' });
    ui();
    await secimYap(userEvent, screen.getByLabelText('sc01_sh01 kod şablonu'), 'veri');
    expect((await screen.findAllByText('Gecersiz kod sablonu')).length).toBeGreaterThan(0);
  });
});

describe('sahne3d 3B ayarları', () => {
  const mevcut = { kamera: 'dolly', ortam: 'altin_saat', kadraj: 'yuksek_yapi' } as const;
  const ac = () => ui({ kodSablon: 'sahne3d', sahne3d: mevcut });

  it('renk seçimi tüm sözlüğü ve mevcut anahtarları gönderir', async () => {
    const calls = mockFetch();
    ac();
    await userEvent.click(screen.getByLabelText('sc01_sh01 renk Turuncu'));
    await waitFor(() => expect(calls[0].body).toEqual({ sahne3d: { ...mevcut, nesne_renk: 'turuncu' } }));
  });

  it('geçersiz hex gönderilmez, geçerli hex gönderilir', async () => {
    const calls = mockFetch();
    ac();
    const inp = screen.getByLabelText('sc01_sh01 özel renk');
    await userEvent.type(inp, '#12');
    await userEvent.click(screen.getByRole('button', { name: 'Özel rengi uygula' }));
    expect(screen.getByText(/Geçersiz renk/)).toBeTruthy();
    expect(calls).toHaveLength(0);
    await userEvent.clear(inp);
    await userEvent.type(inp, '#FF7A1A');
    await userEvent.click(screen.getByRole('button', { name: 'Özel rengi uygula' }));
    await waitFor(() => expect(calls[0].body).toEqual({ sahne3d: { ...mevcut, nesne_renk: '#ff7a1a' } }));
  });

  it('ışık saçma kaydırıcısı emisyon gönderir', async () => {
    const calls = mockFetch();
    ac();
    const r = screen.getByLabelText('sc01_sh01 ışık saçma');
    fireEvent.change(r, { target: { value: '2.5' } });
    fireEvent.keyUp(r);
    await waitFor(() => expect(calls[0].body).toEqual({ sahne3d: { ...mevcut, emisyon: 2.5 } }));
  });

  it('hareket sabit değilken mesafe görünür ve doğrulanır', async () => {
    const calls = mockFetch();
    ui({ kodSablon: 'sahne3d', sahne3d: { ...mevcut, hareket: 'sabit' } });
    expect(screen.queryByLabelText('sc01_sh01 hareket mesafesi (m)')).toBeNull();
    await secimYap(userEvent, screen.getByLabelText('sc01_sh01 nesne hareketi'), 'yukselme');
    await waitFor(() => expect(calls[0].body).toEqual({ sahne3d: { ...mevcut, hareket: 'yukselme' } }));
  });

  it('mesafe aralık dışıysa gönderilmez; geçerliyse hareket_mesafe ile gider', async () => {
    const calls = mockFetch();
    ui({ kodSablon: 'sahne3d', sahne3d: { ...mevcut, hareket: 'yukselme' } });
    const m = screen.getByLabelText('sc01_sh01 hareket mesafesi (m)');
    fireEvent.change(m, { target: { value: '99' } });
    fireEvent.blur(m);
    expect(screen.getByText(/0.01 ile 50/)).toBeTruthy();
    expect(calls).toHaveLength(0);
    fireEvent.change(m, { target: { value: '3' } });
    fireEvent.blur(m);
    await waitFor(() => expect(calls[0].body).toEqual({ sahne3d: { ...mevcut, hareket: 'yukselme', hareket_mesafe: 3 } }));
  });

  it('3B ayarı 422 mesajını satır içinde gösterir', async () => {
    mockFetch({ status: 422, detail: 'sahne3d.emisyon 0..5 olmali' });
    ac();
    await userEvent.click(screen.getByLabelText('sc01_sh01 renk Mavi'));
    expect((await screen.findAllByText('sahne3d.emisyon 0..5 olmali')).length).toBeGreaterThan(0);
  });
});

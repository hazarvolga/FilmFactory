import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { SosyalMerkezPanel } from './SosyalMerkezPanel';

type Cevap = { status: number; body: unknown };
const res = (c: Cevap) => ({ ok: c.status < 400, status: c.status, statusText: 'x', text: async () => JSON.stringify(c.body) }) as Response;

function kur(opts: { engeller?: string[]; hesaplar?: Cevap; taslak?: Cevap } = {}) {
  const calls: { url: string; method: string; body: Record<string, unknown> }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    calls.push({ url, method: init?.method || 'GET', body: init?.body ? JSON.parse(String(init.body)) : {} });
    if (url.endsWith('/sosyal/hazirlik')) {
      return res({ status: 200, body: { on_kosullar: opts.engeller ?? [], govde: 'Aciklama', master: '08_teslim/m.mp4', onerilen_kind: 'reel' } });
    }
    if (url === '/api/sosyal/hesaplar') {
      return res(opts.hesaplar ?? { status: 200, body: { hesaplar: [{ id: 7, platform: 'youtube', ad: 'Kanal' }] } });
    }
    if (url.endsWith('/sosyal/taslak')) {
      const b = JSON.parse(String(init?.body));
      return res(opts.taslak ?? { status: 200, body: b.dry_run ? { ok: true, dry_run: true, plan: { a: 1 } } : { ok: true, dry_run: false, taslak: { id: 99 } } });
    }
    return res({ status: 404, body: {} });
  }));
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

describe('SosyalMerkezPanel', () => {
  it('açılışta hesapları ÇAĞIRMAZ, düğmeyle çağırır', async () => {
    const calls = kur();
    render(<SosyalMerkezPanel slug="f" />);
    await screen.findByText(/^Hazır ·/);
    expect(calls.some((c) => c.url === '/api/sosyal/hesaplar')).toBe(false);
    await userEvent.click(screen.getByRole('button', { name: 'Hesapları getir' }));
    await waitFor(() => expect(calls.some((c) => c.url === '/api/sosyal/hesaplar')).toBe(true));
    expect(await screen.findByText('youtube · Kanal')).toBeTruthy();
    expect(screen.getByText(/Yayınlanmaz\. Yalnızca Sosyal Merkez/)).toBeTruthy();
  });

  it('engeller kırmızı satır olur ve düğmeleri nedenle kilitler', async () => {
    kur({ engeller: ['Lisans raporu yok'] });
    render(<SosyalMerkezPanel slug="f" />);
    expect(await screen.findByText(/Lisans raporu yok/)).toBeTruthy();
    await userEvent.click(screen.getByRole('button', { name: 'Hesapları getir' }));
    await screen.findByText('youtube · Kanal');
    await userEvent.click(screen.getByRole('checkbox'));
    const btn = screen.getByRole('button', { name: 'Taslağı oluştur' }) as HTMLButtonElement;
    expect(btn.disabled).toBe(true);
    expect(screen.getByTestId('sosyal-neden').textContent).toMatch(/ön koşul/);
  });

  it('onay kutusu olmadan oluşturulmaz; önce deneme sonra gerçek payload', async () => {
    const calls = kur();
    render(<SosyalMerkezPanel slug="f" />);
    await screen.findByText(/^Hazır ·/);
    await userEvent.click(screen.getByRole('button', { name: 'Hesapları getir' }));
    await screen.findByText('youtube · Kanal');
    const olustur = screen.getByRole('button', { name: 'Taslağı oluştur' }) as HTMLButtonElement;
    expect(olustur.disabled).toBe(true);
    expect(screen.getByTestId('sosyal-neden').textContent).toMatch(/onay kutusunu/);

    await userEvent.click(screen.getByRole('button', { name: 'Planı doğrula (deneme)' }));
    await waitFor(() => expect(calls.find((c) => c.url.endsWith('/sosyal/taslak'))?.body).toEqual({
      hesap_id: 7, kind: 'reel', govde: 'Aciklama', dry_run: true, onay: false,
    }));
    expect(await screen.findByText(/Plan doğrulandı/)).toBeTruthy();

    await userEvent.click(screen.getByRole('checkbox'));
    expect(olustur.disabled).toBe(false);
    await userEvent.click(olustur);
    await waitFor(() => {
      const t = calls.filter((c) => c.url.endsWith('/sosyal/taslak'));
      expect(t[1].body).toEqual({ hesap_id: 7, kind: 'reel', govde: 'Aciklama', dry_run: false, onay: true });
    });
    expect(await screen.findByText(/yayınlanmadı/)).toBeTruthy();
  });

  it('hesaplar 503 mesajını gösterir', async () => {
    kur({ hesaplar: { status: 503, body: { detail: 'Sosyal Merkez uygulaması kurulu değil.' } } });
    render(<SosyalMerkezPanel slug="f" />);
    await screen.findByText(/^Hazır ·/);
    await userEvent.click(screen.getByRole('button', { name: 'Hesapları getir' }));
    expect(await screen.findByText('Sosyal Merkez uygulaması kurulu değil.')).toBeTruthy();
  });

  it('412 mesajını ve ön koşulları gösterir', async () => {
    kur({ taslak: { status: 412, body: { detail: { mesaj: 'On kosullar saglanmadi.', on_kosullar: ['Reel icin 9:16 yok'] } } } });
    render(<SosyalMerkezPanel slug="f" />);
    await screen.findByText(/^Hazır ·/);
    await userEvent.click(screen.getByRole('button', { name: 'Hesapları getir' }));
    await screen.findByText('youtube · Kanal');
    await userEvent.click(screen.getByRole('button', { name: 'Planı doğrula (deneme)' }));
    expect(await screen.findByText('On kosullar saglanmadi.', { exact: false })).toBeTruthy();
    expect(screen.getByText(/Reel icin 9:16 yok/)).toBeTruthy();
  });
});

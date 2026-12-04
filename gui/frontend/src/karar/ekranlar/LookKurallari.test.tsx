import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { KimliklerEkrani } from './KimliklerEkrani';

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

function kur() {
  let cont: Record<string, unknown> = {
    characters: {}, locations: {}, objects: {}, time_of_day: {},
    capture_lock: 'handheld 35mm, natural light', kurallar_tr: { capture_lock: 'elde 35mm, doğal ışık' },
  };
  const fetchMock = vi.fn<typeof fetch>((input, init) => {
    const url = String(input);
    const m = init?.method ?? 'GET';
    if (url.endsWith('/continuity') && m === 'GET') return Promise.resolve(jsonResponse({ continuity: cont }));
    if (url.endsWith('/continuity') && m === 'PUT') {
      cont = (JSON.parse(String(init?.body)) as { continuity: Record<string, unknown> }).continuity;
      return Promise.resolve(jsonResponse({ continuity: cont }));
    }
    if (url.endsWith('/cast')) return Promise.resolve(jsonResponse({ adaylar: {}, characters: [] }));
    if (url.endsWith('/cast/translate')) return Promise.resolve(jsonResponse({ text: 'castle, power cable' }));
    return Promise.resolve(jsonResponse({}));
  });
  vi.stubGlobal('fetch', fetchMock);
  return { fetchMock, son: () => cont };
}

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe('Hikâye · Look: hiç görünmemesi gerekenler ve çekim kuralları (eski Studio ile birebir)', () => {
  it('olmasın listesi yazılınca neg2en ile çevrilir, etiketler görünür, Kimlikleri kaydet ile yazılır', async () => {
    const { fetchMock, son } = kur();
    render(<KimliklerEkrani slug="gece" grup="characters" gorunum="yasak" />);
    const alan = await screen.findByLabelText('Bu filmde hiç görünmemesi gerekenler');
    fireEvent.change(alan, { target: { value: 'kale, elektrik kablosu' } });
    fireEvent.blur(alan);
    expect(await screen.findByText('castle')).toBeInTheDocument();
    expect(screen.getByText('power cable')).toBeInTheDocument();
    const ceviri = fetchMock.mock.calls.find(([u]) => String(u).endsWith('/cast/translate'));
    expect(JSON.parse(String(ceviri?.[1]?.body))).toMatchObject({ text: 'kale, elektrik kablosu', mode: 'neg2en' });
    fireEvent.click(screen.getByRole('button', { name: 'Kimlikleri kaydet' }));
    await waitFor(() => expect(son().kacinilacaklar_en).toBe('castle, power cable'));
    expect(son().kacinilacaklar).toBe('kale, elektrik kablosu');
  });

  it('çekim dili ve kare denetimi: yedi kural kartı (eski RuleCards)', async () => {
    kur();
    render(<KimliklerEkrani slug="gece" grup="characters" gorunum="kurallar" />);
    for (const baslik of ['Kamera dili', 'Renk dili', 'Dönem ve dünya', 'Ses', 'Bakış yönü', 'Anatomi', 'Fizik ve eşya']) {
      expect(await screen.findByText(baslik)).toBeInTheDocument();
    }
    expect(screen.queryByRole('button', { name: '+ Karakter ekle' })).toBeNull();
  });
});

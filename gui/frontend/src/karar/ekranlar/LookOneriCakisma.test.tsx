import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { DNA_FIELDS, writeField } from '../../lib/lookDna';
import { LookEkrani } from './LookEkrani';

const jsonResponse = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } });

function dolu(deger: string) {
  return DNA_FIELDS.reduce<Record<string, unknown>>((d, f) => writeField(d, f, `${deger} ${f.key}`), { renk_paleti: ['#111111'] });
}

function kur(mevcut: Record<string, unknown>) {
  vi.stubGlobal('fetch', vi.fn<typeof fetch>((input, init) => {
    const url = String(input);
    if (url.endsWith('/look-dna/suggest')) return Promise.resolve(jsonResponse({ dna: dolu('yeni'), uyarilar: [] }));
    if (url.endsWith('/look-dna') && (init?.method ?? 'GET') === 'GET') {
      return Promise.resolve(jsonResponse({ dna: mevcut, var: true, kilitli: false, uyarilar: [], sablon: {} }));
    }
    return Promise.resolve(jsonResponse({}));
  }));
}

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe('Look · öneri çakışma penceresi ve en-boy ipucu (eski Studio ile birebir)', () => {
  it('tüm alanlar doluyken öneri farklıysa pencere açılır: Koru dokunmaz, Değiştir öneriyi yazar', async () => {
    kur(dolu('eski'));
    render(<LookEkrani slug="gece" bolum="lens" />);
    const alan = await screen.findByLabelText('En-boy oranı');
    expect(alan).toHaveValue('eski en_boy_orani');
    fireEvent.click(screen.getByRole('button', { name: 'Brief & Kurallardan öner' }));
    expect(await screen.findByText('Look DNA önerilerini uygula')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Önerilerle değiştir' }));
    await waitFor(() => expect(screen.getByLabelText('En-boy oranı')).toHaveValue('yeni en_boy_orani'));
  });

  it('en-boy boşken projenin oranı "(brief\'ten)" ipucu olarak görünür', async () => {
    kur({});
    render(<LookEkrani slug="gece" bolum="lens" enBoyIpucu="16:9" />);
    expect(await screen.findByLabelText('En-boy oranı')).toHaveAttribute('placeholder', "16:9 (brief'ten)");
  });
});

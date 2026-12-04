import { render, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { Scene } from '../../lib/story';
import { SekanslarPaneli } from './SekanslarPaneli';

const sahne = (no: number, perde: number | string | undefined, ek: Partial<Scene> = {}) =>
  ({ id: `s${no}`, no, baslik: `Sahne ${no}`, perde, mekan: 'peron', saat: 'gece', olay: `olay ${no}`, ...ek }) as Scene;

describe('Hikâye · Sekanslar (eski Studio ile birebir)', () => {
  it('"Sekans N" başlığı, perde, sahne ve süre özeti; perdeler sayısal sırada, belirtilmemiş en sonda; sahne süresi ve özet', () => {
    render(<SekanslarPaneli sahneler={[sahne(3, 2, { sure_sn: 5 }), sahne(1, 1, { sure_sn: 4 }), sahne(4, undefined), sahne(2, 1)]} />);
    const bolumler = screen.getAllByRole('region');
    expect(bolumler.map((b) => b.getAttribute('aria-label'))).toEqual(['Sekans 1', 'Sekans 2', 'Sekans 3']);
    expect(within(bolumler[0]).getByText(/Perde 1 · 2 sahne · 4 sn/)).toBeInTheDocument();
    expect(within(bolumler[2]).getByText(/Perde belirtilmemiş · 1 sahne/)).toBeInTheDocument();
    expect(within(bolumler[0]).getByText('4 sn')).toBeInTheDocument();
    expect(within(bolumler[0]).getByText(/peron · gece · olay 1/)).toBeInTheDocument();
  });

  it('tek perdede ayrı sekans olmadığını söyler; sahne yoksa yönlendirir', () => {
    const { unmount } = render(<SekanslarPaneli sahneler={[sahne(1, 1), sahne(2, 1)]} />);
    expect(screen.getByText(/tek perdede; ayrı sekans ayrımı yok/)).toBeInTheDocument();
    unmount();
    render(<SekanslarPaneli sahneler={[]} />);
    expect(screen.getByText(/önce senaryo sahneleri oluşturulmalıdır/)).toBeInTheDocument();
  });
});

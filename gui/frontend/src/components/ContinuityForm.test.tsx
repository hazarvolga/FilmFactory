import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ContinuityForm } from './ContinuityForm';

function cevap(body: unknown) {
  return { ok: true, status: 200, statusText: '', text: async () => JSON.stringify(body) } as Response;
}

function kur(continuity: object, aspectHint?: string) {
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
    const url = String(input);
    if (url.endsWith('/cast')) return cevap({ adaylar: { characters: {}, locations: {}, objects: {}, time_of_day: {} }, isler: [] });
    if (url.includes('/look-dna')) return cevap({ var: false, kilitli: false, dna: {}, sablon: {}, uyarilar: [] });
    return cevap({});
  }));
  render(<ContinuityForm slug="amat" text={JSON.stringify(continuity)} onChange={() => {}} notify={() => {}} hasBrief
    onGoBrief={() => {}} onSave={async () => true} onReload={async () => {}} aspectHint={aspectHint} />);
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('ContinuityForm sekme düzeni', () => {
  it('sekmeler dünya ve çekim dili önce gelecek sırada', () => {
    kur({});
    const adlar = screen.getAllByRole('tab').map((t) => (t.textContent || '').replace(/\d+$/, '').trim());
    expect(adlar).toEqual(['Dünya ve çekim dili', 'Karakterler', 'Mekânlar', 'Günün saatleri', 'Nesneler']);
  });

  it('boş filmde dünya ve çekim dili sekmesi açılır, kayıt varsa karakterler', () => {
    kur({});
    expect(screen.getByRole('tab', { name: /Dünya ve çekim dili/ })).toHaveAttribute('aria-selected', 'true');
  });

  it('kimlik varsa karakterler sekmesi açılır ve kullanıcı sekmeyi değiştirebilir', async () => {
    kur({ characters: { marangoz: 'a carpenter' } });
    expect(screen.getByRole('tab', { name: /Karakterler/ })).toHaveAttribute('aria-selected', 'true');
    await userEvent.click(screen.getByRole('tab', { name: /Dünya ve çekim dili/ }));
    expect(screen.getByRole('tab', { name: /Dünya ve çekim dili/ })).toHaveAttribute('aria-selected', 'true');
  });

  it('Look DNA dünya ve çekim dili sekmesinde, en-boy ipucu brief kaynaklı', async () => {
    kur({}, '21:9');
    expect(await screen.findByLabelText('Look DNA')).toBeInTheDocument();
    expect(await screen.findByPlaceholderText("21:9 (brief'ten)")).toBeInTheDocument();
  });
});

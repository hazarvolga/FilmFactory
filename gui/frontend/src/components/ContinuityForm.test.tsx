import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ContinuityForm } from './ContinuityForm';

function cevap(body: unknown) {
  return { ok: true, status: 200, statusText: '', text: async () => JSON.stringify(body) } as Response;
}

type Ek = { sekmeIstegi?: { tab: string; n: number }; sekmeKilitli?: boolean };

function kur(continuity: object, aspectHint?: string, ek: Ek = {}) {
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
    const url = String(input);
    if (url.endsWith('/cast')) return cevap({ adaylar: { characters: {}, locations: {}, objects: {}, time_of_day: {} }, isler: [] });
    if (url.includes('/look-dna')) return cevap({ var: false, kilitli: false, dna: {}, sablon: {}, uyarilar: [] });
    return cevap({});
  }));
  render(<ContinuityForm slug="amat" text={JSON.stringify(continuity)} onChange={() => {}} notify={() => {}} hasBrief
    onGoBrief={() => {}} onSave={async () => true} onReload={async () => {}} aspectHint={aspectHint} {...ek} />);
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('ContinuityForm sekme düzeni', () => {
  it('sekmeler dünya ve çekim dili önce gelecek sırada', () => {
    kur({});
    const adlar = screen.getAllByRole('tab').map((t) => (t.textContent || '').replace(/\d+$/, '').trim());
    expect(adlar).toEqual(['Ton ve stil', 'Karakterler', 'Mekânlar', 'Günün saatleri', 'Nesneler']);
  });

  it('boş filmde dünya ve çekim dili sekmesi açılır, kayıt varsa karakterler', () => {
    kur({});
    expect(screen.getByRole('tab', { name: /Ton ve stil/ })).toHaveAttribute('aria-selected', 'true');
  });

  it('kimlik varsa karakterler sekmesi açılır ve kullanıcı sekmeyi değiştirebilir', async () => {
    kur({ characters: { marangoz: 'a carpenter' } });
    expect(screen.getByRole('tab', { name: /Karakterler/ })).toHaveAttribute('aria-selected', 'true');
    await userEvent.click(screen.getByRole('tab', { name: /Ton ve stil/ }));
    expect(screen.getByRole('tab', { name: /Ton ve stil/ })).toHaveAttribute('aria-selected', 'true');
  });

  it('Look DNA dünya ve çekim dili sekmesinde, en-boy ipucu brief kaynaklı', async () => {
    kur({}, '21:9');
    expect(await screen.findByLabelText('Look DNA')).toBeInTheDocument();
    expect(await screen.findByPlaceholderText("21:9 (brief'ten)")).toBeInTheDocument();
  });
});

describe('ContinuityForm gömülü (akış adımı) sekme kilidi', () => {
  const sekmeAdlari = () => screen.getAllByRole('tab').map((t) => (t.textContent || '').replace(/\d+$/, '').trim());

  it('kimlik adımında (characters) şerit yalnız kimlik gruplarıyla çıkar; Mekânlar seçilince mekân ekleme formu açılır', async () => {
    kur({ characters: { marangoz: 'a carpenter' } }, undefined, { sekmeIstegi: { tab: 'characters', n: 1 }, sekmeKilitli: true });
    expect(screen.getByRole('tablist', { name: 'Kimlik grupları' })).toBeInTheDocument();
    expect(sekmeAdlari()).toEqual(['Karakterler', 'Mekânlar', 'Günün saatleri', 'Nesneler']);
    expect(screen.getByRole('tab', { name: /Karakterler/ })).toHaveAttribute('aria-selected', 'true');
    await userEvent.click(screen.getByRole('tab', { name: /Mekânlar/ }));
    expect(screen.getByRole('tab', { name: /Mekânlar/ })).toHaveAttribute('aria-selected', 'true');
    await userEvent.click(screen.getByRole('button', { name: '+ Mekân ekle' }));
    expect(screen.getByPlaceholderText('örnek: Mutfak penceresi')).toBeInTheDocument();
  });

  it('Ton ve stil adımında (rules) şerit yok, sekme kurallara kilitli', () => {
    kur({ characters: { marangoz: 'a carpenter' } }, undefined, { sekmeIstegi: { tab: 'rules', n: 1 }, sekmeKilitli: true });
    expect(screen.queryByRole('tablist')).toBeNull();
    expect(screen.queryByRole('button', { name: '+ Karakter ekle' })).toBeNull();
  });
});

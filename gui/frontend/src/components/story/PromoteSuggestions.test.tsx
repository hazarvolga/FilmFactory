import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { PromoteSuggestions } from './PromoteSuggestions';
import type { Suggestion } from '../../lib/story';

const SUG: Suggestion[] = [
  { tur: 'karakter', ad: 'Kaptan', sahneler: [1] },
  { tur: 'mekan', ad: 'Liman', sahneler: [2] },
];

function mockFetch() {
  const calls: { url: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    return { ok: true, status: 200, text: async () => JSON.stringify({ eklenen: [{}], atlanan: [], yazildi: true }) } as Response;
  }));
  return calls;
}

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe('PromoteSuggestions', () => {
  it('seçim yokken "Seçilileri terfi et" kapalıdır ve hiç istek göndermez', async () => {
    const calls = mockFetch();
    render(<PromoteSuggestions slug="f" suggestions={SUG} notify={vi.fn()} onDone={vi.fn()} />);
    const btn = screen.getByRole('button', { name: /Seçilileri terfi et \(0\)/ });
    expect(btn).toBeDisabled();
    await userEvent.click(btn);
    expect(calls).toHaveLength(0);
  });

  it('seçilenleri adlar olarak gönderir (boş gövde yok)', async () => {
    const calls = mockFetch();
    const onDone = vi.fn();
    render(<PromoteSuggestions slug="f" suggestions={SUG} notify={vi.fn()} onDone={onDone} />);
    await userEvent.click(screen.getByLabelText('Liman seç'));
    await userEvent.click(screen.getByRole('button', { name: /Seçilileri terfi et \(1\)/ }));
    await waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0].url).toBe('/api/projects/f/story/promote-suggestions');
    expect(calls[0].body).toEqual({ adlar: ['Liman'] });
    await waitFor(() => expect(onDone).toHaveBeenCalled());
  });

  it('"Hepsini terfi et" onaydan sonra tumu=true gönderir', async () => {
    const calls = mockFetch();
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    render(<PromoteSuggestions slug="f" suggestions={SUG} notify={vi.fn()} onDone={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: 'Hepsini terfi et' }));
    await waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0].body).toEqual({ tumu: true });
  });

  it('onay verilmezse "Hepsini terfi et" istek göndermez', async () => {
    const calls = mockFetch();
    vi.spyOn(window, 'confirm').mockReturnValue(false);
    render(<PromoteSuggestions slug="f" suggestions={SUG} notify={vi.fn()} onDone={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: 'Hepsini terfi et' }));
    expect(calls).toHaveLength(0);
  });
});

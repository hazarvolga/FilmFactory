import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { CharacterKind } from './CharacterKind';
import { secimYap } from '../../test-utils/select';

describe('CharacterKind', () => {
  it('seçilen türü sunucuya yazar ve listeyi yeniler', async () => {
    const cagrilar: { url: string; body: unknown }[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      cagrilar.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      return { ok: true, status: 200, text: async () => JSON.stringify({ id: 'kitten', tur: 'yaratik' }) } as Response;
    }));
    const onChanged = vi.fn(async () => {});
    render(<CharacterKind slug="film" id="kitten" tur="hayvan" acik={false} disabled={false} notify={vi.fn()} onChanged={onChanged} />);
    expect(screen.getByText(/Tariften çıkarıldı/)).toBeInTheDocument();
    await secimYap(userEvent, screen.getByLabelText('Karakter türü'), 'yaratik');
    await waitFor(() => expect(onChanged).toHaveBeenCalled());
    expect(cagrilar[0].url).toMatch(/cast\/characters\/kitten\/kind$/);
    expect(cagrilar[0].body).toEqual({ tur: 'yaratik' });
  });
});

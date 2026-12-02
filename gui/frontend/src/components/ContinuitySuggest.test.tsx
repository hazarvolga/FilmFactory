import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ContinuitySuggest } from './ContinuitySuggest';

const MESAJ = 'Dil modelinin yaniti kesildi (cok fazla plan veya kimlik).';

function yanit(ok: boolean, status: number, body: unknown) {
  return { ok, status, statusText: '', text: async () => JSON.stringify(body) } as Response;
}

function kur(fetchFn: ReturnType<typeof vi.fn>) {
  vi.stubGlobal('fetch', fetchFn);
  const notify = vi.fn();
  render(<ContinuitySuggest slug="amat" data={{}} onApply={() => {}} notify={notify} hasBrief onGoBrief={() => {}} />);
  return notify;
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('ContinuitySuggest hata gösterimi', () => {
  it('öneri başarısız olunca hata panelde kalıcı görünür ve yeniden denenebilir', async () => {
    const f = vi.fn()
      .mockResolvedValueOnce(yanit(false, 502, { detail: MESAJ }))
      .mockResolvedValueOnce(yanit(true, 200, { oneri: { characters: {}, locations: {}, time_of_day: {}, capture_lock: '', grade_lock: '', plan_baglari: [] }, uyarilar: [] }));
    kur(f);
    await userEvent.click(screen.getByRole('button', { name: "Brief'ten görsel kilit öner" }));
    const uyari = await screen.findByRole('alert');
    expect(uyari).toHaveTextContent(MESAJ);
    await userEvent.click(screen.getByRole('button', { name: 'Yeniden dene' }));
    await waitFor(() => expect(screen.queryByRole('alert')).toBeNull());
    expect(f).toHaveBeenCalledTimes(2);
  });
});

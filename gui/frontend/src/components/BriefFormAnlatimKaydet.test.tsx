import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { BriefForm } from './BriefForm';

const SABLON = '# Brief: T\n\n- Amaç (bu film ne işe yarayacak):\n';

function kur(anlatim: string, savedAnlatim: string) {
  const fetchMock = vi.fn(async () => ({ ok: true, status: 200, text: async () => '{}' }) as Response);
  vi.stubGlobal('fetch', fetchMock);
  render(<BriefForm slug="film" briefMd={SABLON} anlatim={anlatim} savedAnlatim={savedAnlatim} onChange={() => {}} onAnlatim={() => {}} notify={vi.fn()} />);
  return fetchMock;
}
const putSayisi = (m: ReturnType<typeof vi.fn>) =>
  m.mock.calls.filter((c) => String(c[0]).endsWith('/brief/anlatim') && (c[1] as RequestInit | undefined)?.method === 'PUT').length;

afterEach(() => { vi.unstubAllGlobals(); });

describe('Anlatım kaydı görünür geri bildirim', () => {
  it('Kaydet PUT /brief/anlatim çağırır ve "Kaydedildi · SS:DD" gösterir; değişmeden ikinci basış "Değişiklik yok" der', async () => {
    const f = kur('yeni metin', 'eski metin');
    await userEvent.click(screen.getByRole('button', { name: 'Kaydet' }));
    expect(await screen.findByText(/^Kaydedildi · \d{2}:\d{2}$/)).toBeInTheDocument();
    expect(putSayisi(f)).toBe(1);
    await userEvent.click(screen.getByRole('button', { name: 'Kaydet' }));
    expect(await screen.findByText('Değişiklik yok')).toBeInTheDocument();
    expect(putSayisi(f)).toBe(1);
  });

  it('kayıt sürerken düğme pasiftir', async () => {
    let bitir: (r: Response) => void = () => {};
    const f = vi.fn(() => new Promise<Response>((r) => { bitir = r; }));
    vi.stubGlobal('fetch', f);
    render(<BriefForm slug="film" briefMd={SABLON} anlatim="yeni" savedAnlatim="eski" onChange={() => {}} onAnlatim={() => {}} notify={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: 'Kaydet' }));
    expect(screen.getByRole('button', { name: 'Kaydediliyor...' })).toBeDisabled();
    bitir({ ok: true, status: 200, text: async () => '{}' } as Response);
    expect(await screen.findByText(/^Kaydedildi/)).toBeInTheDocument();
  });
});

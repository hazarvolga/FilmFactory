import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { SesMiksView } from './SesMiksView';

afterEach(() => { vi.unstubAllGlobals(); });

describe('Üretim ekranı ilk yükleme ve kalıcı hata şeridi', () => {
  it('okuma başarısızsa kalıcı uyarı ve "Yeniden dene" çıkar; yeniden deneme tekrar okur', async () => {
    const f = vi.fn(async () => ({ ok: false, status: 500, statusText: 'x', text: async () => '{"detail":"sunucu kapalı"}' }) as Response);
    vi.stubGlobal('fetch', f);
    render(<SesMiksView slug="f" refreshTick={0} notify={vi.fn()} />);
    expect(screen.getByRole('status')).toHaveTextContent('Yükleniyor');
    const uyari = await screen.findByRole('alert');
    expect(uyari).toHaveTextContent('Veri okunamadı: sunucu kapalı');
    const once = f.mock.calls.length;
    await userEvent.click(screen.getByRole('button', { name: 'Yeniden dene' }));
    expect(f.mock.calls.length).toBeGreaterThan(once);
  });
});

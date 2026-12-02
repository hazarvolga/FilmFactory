import { render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { SekanslarGorunumu } from './SekanslarGorunumu';

const { apiFetch } = vi.hoisted(() => ({ apiFetch: vi.fn() }));
vi.mock('../../api', () => ({ apiFetch }));

const sahne = (no: number, perde: number, sure: number) => ({ id: `sc${no}`, no, baslik: `Sahne ${no}`, perde, sure_sn: sure, mekan: 'liman', saat: 'gece' });

describe('SekanslarGorunumu', () => {
  beforeEach(() => { apiFetch.mockReset(); });

  it('yalnız GET /story okur; sekansları ve süre toplamını yazar, hiçbir yazma isteği yok', async () => {
    apiFetch.mockResolvedValue({ sahneler: [sahne(1, 1, 2.34), sahne(2, 1, 3), sahne(3, 2, 4)] });
    render(<SekanslarGorunumu slug="amat" refreshTick={0} />);
    expect(await screen.findByRole('region', { name: 'Sekans 1' })).toHaveTextContent('perde 1 · 2 sahne · 5.3 sn');
    expect(screen.getByRole('region', { name: 'Sekans 2' })).toHaveTextContent('1 sahne');
    expect(apiFetch).toHaveBeenCalledTimes(1);
    expect(apiFetch).toHaveBeenCalledWith('/api/projects/amat/story');
  });

  it('sahne yoksa açıklayıcı not; tek perdede "ayrı sekans ayrımı yok" notu', async () => {
    apiFetch.mockResolvedValueOnce({ sahneler: [] });
    const { unmount } = render(<SekanslarGorunumu slug="f" refreshTick={0} />);
    expect(await screen.findByText(/Henüz sahne yok/)).toBeInTheDocument();
    unmount();
    apiFetch.mockResolvedValueOnce({ sahneler: [sahne(1, 1, 2), sahne(2, 1, 2)] });
    render(<SekanslarGorunumu slug="f" refreshTick={0} />);
    expect(await screen.findByText(/tek perdede/)).toBeInTheDocument();
  });

  it('okuma hatasında uyarı verir', async () => {
    apiFetch.mockRejectedValue(new Error('kapalı'));
    render(<SekanslarGorunumu slug="f" refreshTick={0} />);
    await screen.findByText(/okunamadı/);
    expect(screen.getByRole('alert')).toHaveTextContent('Sekanslar okunamadı: kapalı');
  });
});

import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { DailiesHub } from './DailiesHub';

vi.mock('./DailiesEkrani', () => ({
  DailiesEkrani: () => <section aria-label="Dailies çalışma alanı">eski dailies</section>,
}));

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

afterEach(() => vi.restoreAllMocks());

function take(id: string, shot: string, extra: Record<string, unknown> = {}) {
  return {
    take: id, shot, katman: 'taslak', genislik: '', yukseklik: '', seed: '', sure_sn: '6', kapi: '', gurultu: '',
    orta_akis: '', karar: '', not: '', mp4_rel: `04_cekim/${id}.mp4`, sheet_rel: null, ...extra,
  };
}
const VERI = {
  slug: 'f', total_takes: 3, dur_active: false,
  groups: [
    { shot_id: 'P01', purpose: 'Açılış', priority: 'HERO', selected_take: null, takes: [take('t1', 'P01'), take('t2', 'P01', { not: 'Işık sert' })] },
    { shot_id: 'P02', purpose: 'Kovalama', priority: 'HERO', selected_take: 't3', takes: [take('t3', 'P02', { karar: 'SECILDI' })] },
    { shot_id: 'P03', purpose: 'Final', priority: 'HERO', selected_take: null, takes: [] },
  ],
};

function kur(veri: unknown = VERI, ayar?: (url: string, init?: RequestInit) => Response | undefined) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const url = String(input);
    const o = ayar?.(url, init);
    if (o) return o;
    if (url.endsWith('/dailies')) return json(veri);
    return json({ dailies: veri });
  });
}

describe('DailiesHub', () => {
  it('planlar listelenir, ilk planın take şeridi ve oynatıcı görünür', async () => {
    kur();
    const { container } = render(<DailiesHub slug="f" />);
    expect(await screen.findAllByRole('option')).toHaveLength(3);
    expect(screen.getByText('2 take · Karar bekliyor')).toBeInTheDocument();
    expect(screen.getByText('Seçildi')).toBeInTheDocument();
    expect(container.querySelector('video[controls]')).not.toBeNull();
    expect(screen.getByRole('button', { name: 'Take A' })).toBeInTheDocument();
  });

  it('Take kurguya al mevcut vote ucunu SECILDI ile çağırır', async () => {
    const mock = kur();
    render(<DailiesHub slug="f" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Take A\'yı kurguya al' }));
    await waitFor(() => {
      const c = mock.mock.calls.find(([, i]) => i?.method === 'PATCH');
      expect(String(c![0])).toBe('/api/projects/f/dailies/t1/vote');
      expect(JSON.parse(String(c![1]!.body))).toEqual({ karar: 'SECILDI' });
    });
  });

  it('take B seçilince eylem B için çalışır', async () => {
    const mock = kur();
    render(<DailiesHub slug="f" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Take B' }));
    fireEvent.click(screen.getByRole('button', { name: 'Take B\'yi kurguya al' }));
    await waitFor(() => expect(mock.mock.calls.some(([u]) => String(u).endsWith('/dailies/t2/vote'))).toBe(true));
  });

  it('Yeniden çekim iste RED oyunu ve ardından kurtarma planını çağırır', async () => {
    const mock = kur(VERI, (u) => (u.endsWith('/kurtarma/plan')
      ? json({ shot_id: 'P01', max_deneme: 3, plan: { deneme_no: 1, hata_sinifi: 'genel', degisen_alan: null, eski: null, yeni: null, diff_ozeti: 'Seed değişsin' } })
      : undefined));
    render(<DailiesHub slug="f" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Yeniden çekim iste' }));
    await waitFor(() => expect(screen.getByText(/Seed değişsin/)).toBeInTheDocument());
    const yollar = mock.mock.calls.filter(([, i]) => i?.method === 'PATCH' || i?.method === 'POST').map(([u]) => String(u));
    expect(yollar).toEqual(['/api/projects/f/dailies/t1/vote', '/api/projects/f/kurtarma/plan']);
  });

  it('RED başarısızsa kurtarma çağrılmaz', async () => {
    const mock = kur(VERI, (u, i) => (i?.method === 'PATCH' ? json({ detail: 'oy yazılamadı' }, 500) : undefined));
    render(<DailiesHub slug="f" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Yeniden çekim iste' }));
    expect(await screen.findByText(/oy yazılamadı/)).toBeInTheDocument();
    expect(mock.mock.calls.some(([u]) => String(u).endsWith('/kurtarma/plan'))).toBe(false);
  });

  it('tek take iken A/B karşılaştır yok, iki take iken iki video açar', async () => {
    kur();
    const { container } = render(<DailiesHub slug="f" />);
    await screen.findAllByRole('option');
    fireEvent.click(screen.getByRole('button', { name: 'A/B karşılaştır' }));
    expect(container.querySelectorAll('video').length).toBeGreaterThanOrEqual(2);
    fireEvent.click(screen.getAllByRole('option')[1]!);
    expect(screen.queryByRole('button', { name: 'A/B karşılaştır' })).toBeNull();
  });

  it('take yokken yer tutucu ve eylemler devre dışı', async () => {
    kur();
    render(<DailiesHub slug="f" />);
    fireEvent.click((await screen.findAllByRole('option'))[2]!);
    expect(screen.getByText('Take yok')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Take\'i kurguya al' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Yeniden çekim iste' })).toBeDisabled();
  });

  it('saltOkunur iken eylemler devre dışı', async () => {
    kur();
    render(<DailiesHub slug="f" saltOkunur />);
    expect(await screen.findByRole('button', { name: 'Take A\'yı kurguya al' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Yeniden çekim iste' })).toBeDisabled();
  });

  it('/dailies 500 iken hata görünür ve Gelişmiş açılır', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(json({ detail: 'dailies patladı' }, 500));
    render(<DailiesHub slug="f" />);
    expect(await screen.findByText(/dailies patladı/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', { name: 'Gelişmiş' }));
    expect(screen.getByRole('region', { name: 'Dailies çalışma alanı' })).toBeInTheDocument();
  });

  it('plansız filmde çökmez', async () => {
    kur({ ...VERI, groups: [], total_takes: 0 });
    render(<DailiesHub slug="f" />);
    expect(await screen.findByText('Henüz plan yok')).toBeInTheDocument();
  });
});

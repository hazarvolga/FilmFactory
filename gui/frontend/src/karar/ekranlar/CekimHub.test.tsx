import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { CekimHub } from './CekimHub';

vi.mock('./CekimEkrani', () => ({
  CekimEkrani: () => <section aria-label="Çekim çalışma alanı">eski çekim</section>,
}));

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

afterEach(() => vi.restoreAllMocks());

function plan(id: string, extra: Record<string, unknown> = {}) {
  return { id, priority: 'HERO', engine: 'h3', duration_s: 6, purpose: `Amaç ${id}`, keyframe: `03_previz/${id}.png`, ...extra };
}
const SB = { slug: 'f', aspect: '16:9', fps: 24, shots: [plan('P01'), plan('P02', { engine: 'kod' }), plan('P03', { keyframe: null })] };
const KUYRUK = {
  items: [{ id: 7, ad: 'f · P02 (taslak)', durum: 'bekliyor', tahmin_dk: 10, komut: ['cekim', 'Filmler/f', '--katman', 'taslak', '--sadece', 'P02'] }],
  pending_minutes: 10,
};

function kur(opts: { sb?: unknown; kuyrukDurum?: number } = {}) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const url = String(input);
    if (init?.method === 'POST' && url === '/api/queue/items') return json({ queue: KUYRUK });
    if (url === '/api/queue') return opts.kuyrukDurum ? json({ detail: 'kuyruk yok' }, opts.kuyrukDurum) : json(KUYRUK);
    if (url.endsWith('/storyboard')) return json(opts.sb ?? SB);
    return json({});
  });
}

describe('CekimHub', () => {
  it('plan listesi, seçili planın motoru ve katman çipini gösterir', async () => {
    kur();
    render(<CekimHub slug="f" />);
    expect(await screen.findAllByRole('option')).toHaveLength(3);
    expect(screen.getByText('Motor').nextElementSibling).toHaveTextContent('h3');
    expect(within(screen.getByRole('radiogroup', { name: 'Katman' })).getByRole('radio', { name: 'taslak' })).toHaveAttribute('aria-checked', 'true');
    expect(screen.getByText('6 sn')).toBeInTheDocument();
  });

  it('Kuyruğa ekle seçili plan için --sadece planId ile POST eder', async () => {
    const mock = kur();
    render(<CekimHub slug="f" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Kuyruğa ekle' }));
    await waitFor(() => {
      const c = mock.mock.calls.find(([u, i]) => String(u) === '/api/queue/items' && i?.method === 'POST');
      expect(c).toBeDefined();
      const g = JSON.parse(String(c![1]!.body));
      expect(g.komut).toEqual(['cekim', 'Filmler/f', '--katman', 'taslak', '--sadece', 'P01']);
    });
  });

  it('kuyruk satırları tabloda rozetle görünür, kuyruktaki plan listede işaretlenir', async () => {
    kur();
    render(<CekimHub slug="f" />);
    const tablo = await screen.findByRole('table', { name: 'İş kuyruğu' });
    expect(within(tablo).getByText('f · P02 (taslak)')).toBeInTheDocument();
    expect(screen.getAllByText('Kuyrukta').length).toBeGreaterThan(0);
  });

  it('/api/queue 500 iken hata görünür, plan listesi bozulmaz', async () => {
    kur({ kuyrukDurum: 500 });
    render(<CekimHub slug="f" />);
    expect(await screen.findByText(/kuyruk yok/)).toBeInTheDocument();
    expect(screen.getAllByRole('option')).toHaveLength(3);
    expect(screen.getByRole('button', { name: 'Kuyruğa ekle' })).toBeEnabled();
  });

  it('saltOkunur iken Kuyruğa ekle devre dışı', async () => {
    kur();
    render(<CekimHub slug="f" saltOkunur />);
    expect(await screen.findByRole('button', { name: 'Kuyruğa ekle' })).toBeDisabled();
  });

  it('plansız filmde yer tutucu gösterir', async () => {
    kur({ sb: { ...SB, shots: [] } });
    render(<CekimHub slug="f" />);
    expect(await screen.findByText('Henüz plan yok')).toBeInTheDocument();
  });

  it('Gelişmiş sekmesi eski Çekim çalışma alanını açar', async () => {
    kur();
    render(<CekimHub slug="f" />);
    fireEvent.click(await screen.findByRole('tab', { name: 'Gelişmiş' }));
    expect(screen.getByRole('region', { name: 'Çekim çalışma alanı' })).toBeInTheDocument();
  });
  it('bitmiş ve başka filmin kuyruk işleri plana rozet koymaz', async () => {
    const kuyruk = {
      items: [
        { id: 1, ad: 'bitti', durum: 'tamam', komut: ['cekim', 'Filmler/f', '--sadece', 'P01'] },
        { id: 2, ad: 'baska film', durum: 'bekliyor', komut: ['cekim', 'Filmler/baska', '--sadece', 'P02'] },
      ],
      pending_minutes: 0,
    };
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url === '/api/queue') return json(kuyruk);
      if (url.endsWith('/storyboard')) return json(SB);
      return json({});
    });
    render(<CekimHub slug="f" />);
    await screen.findAllByRole('option');
    await waitFor(() => expect(screen.getByText('baska film')).toBeInTheDocument());
    expect(screen.queryByText('Kuyrukta')).toBeNull();
    expect(screen.queryByText('Çalışıyor')).toBeNull();
  });

  it('saltOkunur iken Gelişmiş sekmesi okunur kalır ama yazan kontroller kilitli', async () => {
    kur();
    render(<CekimHub slug="f" saltOkunur />);
    fireEvent.click(await screen.findByRole('tab', { name: 'Gelişmiş' }));
    expect(screen.getByRole('region', { name: 'Çekim çalışma alanı' }).closest('fieldset')).toBeDisabled();
    expect(screen.getByRole('tab', { name: 'Ayrıntı' })).toBeEnabled();
  });
});

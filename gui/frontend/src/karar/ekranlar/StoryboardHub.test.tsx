import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { StoryboardHub } from './StoryboardHub';

vi.mock('./StoryboardEkrani', () => ({
  StoryboardEkrani: () => <section aria-label="Storyboard çalışma alanı">eski storyboard</section>,
}));

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

afterEach(() => vi.restoreAllMocks());

const KAPALI = { bakis_yonu: false, anatomi: false, fizik: false };
const ACIK = { bakis_yonu: true, anatomi: true, fizik: true };

function shot(id: string, extra: Record<string, unknown> = {}) {
  return {
    id, scene: 1, priority: 'HERO', engine: 'h3', size: 'wide', angle: 'eye-level', move: 'dolly in',
    duration_s: 6, purpose: `Amaç ${id}`, action: `Eylem ${id}`, emotion: '', start_state: '', lighting: '',
    keyframe: `03_previz/keyframes/${id}.png`, candidates: [], gates: KAPALI, ...extra,
  };
}

const SB3 = { slug: 'f', aspect: '16:9', fps: 24, boards: [], animatics: [], shots: [shot('P01'), shot('P02', { gates: ACIK }), shot('P03', { keyframe: null })] };

function kur(sb: unknown = SB3, patch?: (url: string, init?: RequestInit) => Response) {
  const mock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const url = String(input);
    if (init?.method === 'PATCH' && patch) return patch(url, init);
    if (url.endsWith('/storyboard')) return json(sb);
    return json({});
  });
  return mock;
}

describe('StoryboardHub', () => {
  it('plan listesini ve ilk planın ayrıntısını gösterir', async () => {
    kur();
    render(<StoryboardHub slug="f" />);
    expect(await screen.findAllByRole('option')).toHaveLength(3);
    expect(screen.getByText('Kamera')).toBeInTheDocument();
    expect(screen.getByText('dolly in')).toBeInTheDocument();
    expect(screen.getByText('Amaç P01', { selector: 'p, dd, span' })).toBeInTheDocument();
  });

  it('plana tıklayınca sağ panel o planı gösterir', async () => {
    kur();
    render(<StoryboardHub slug="f" />);
    fireEvent.click((await screen.findAllByRole('option'))[1]!);
    expect(screen.getByText('Amaç P02', { selector: 'p, dd, span' })).toBeInTheDocument();
  });

  it('Kareyi onayla üç kapıyı açan PATCH isteğini gönderir', async () => {
    const mock = kur(SB3, () => json({ storyboard: SB3 }));
    render(<StoryboardHub slug="f" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Kareyi onayla' }));
    await waitFor(() => {
      const c = mock.mock.calls.find(([, i]) => i?.method === 'PATCH');
      expect(c).toBeDefined();
      expect(String(c![0])).toBe('/api/projects/f/shots/P01/gate');
      expect(JSON.parse(String(c![1]!.body))).toEqual({ gates: ACIK });
    });
  });

  it('kapıları zaten açık planda Onayı geri al çıkar', async () => {
    kur();
    render(<StoryboardHub slug="f" />);
    fireEvent.click((await screen.findAllByRole('option'))[1]!);
    expect(screen.getByRole('button', { name: 'Onayı geri al' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Kareyi onayla' })).toBeNull();
  });

  it('keyframe yoksa Kareyi onayla devre dışı ve yer tutucu görünür', async () => {
    kur();
    render(<StoryboardHub slug="f" />);
    fireEvent.click((await screen.findAllByRole('option'))[2]!);
    expect(screen.getByRole('button', { name: 'Kareyi onayla' })).toBeDisabled();
    expect(screen.getByText('Kare yok')).toBeInTheDocument();
  });

  it('saltOkunur iken Kareyi onayla devre dışı', async () => {
    kur();
    render(<StoryboardHub slug="f" saltOkunur />);
    expect(await screen.findByRole('button', { name: 'Kareyi onayla' })).toBeDisabled();
  });

  it('plansız filmde yer tutucu gösterir ve çökmez', async () => {
    kur({ ...SB3, shots: [] });
    render(<StoryboardHub slug="f" />);
    expect(await screen.findByText('Henüz plan yok')).toBeInTheDocument();
  });

  it('/storyboard 500 ise hata görünür ve Gelişmiş sekmesi açılır', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(json({ detail: 'sunucu patladı' }, 500));
    render(<StoryboardHub slug="f" />);
    expect(await screen.findByText(/sunucu patladı/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', { name: 'Gelişmiş' }));
    expect(screen.getByRole('region', { name: 'Storyboard çalışma alanı' })).toBeInTheDocument();
  });
});

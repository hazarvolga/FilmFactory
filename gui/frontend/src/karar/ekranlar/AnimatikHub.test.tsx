import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AnimatikHub, sekanslaraAyir } from './AnimatikHub';

vi.mock('./AnimatikEkrani', () => ({
  AnimatikEkrani: () => <section aria-label="Animatik çalışma alanı">eski animatik</section>,
}));
vi.mock('../api', async (orig) => ({ ...(await orig<typeof import('../api')>()), isGunluguneAboneOl: vi.fn() }));

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}
afterEach(() => vi.restoreAllMocks());

function plan(id: string, scene: number | null, sure: number, extra: Record<string, unknown> = {}) {
  return { id, scene, duration_s: sure, purpose: `Amaç ${id}`, keyframe: `03_previz/keyframes/${id}.png`, ...extra };
}
const SB = {
  slug: 'f', aspect: '16:9', fps: 24, animatics: [],
  shots: [plan('P01', 1, 6), plan('P02', 1, 6), plan('P03', 2, 4, { keyframe: null })],
};
const MUZIK = { slug: 'f', mx_tam_rel: '06_ses/muzik/MX_tam.wav', cues: [{ id: '1M1', maket: '06_ses/muzik/maket.wav' }] };

function kur(sb: unknown = SB, muzik: unknown = MUZIK) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const url = String(input);
    if (init?.method === 'POST' && url.endsWith('/storyboard/animatic')) return json({ job_id: 'j1' });
    if (url.endsWith('/storyboard')) return json(sb);
    if (url.endsWith('/music')) return json(muzik);
    return json({});
  });
}

describe('sekanslaraAyir', () => {
  it('scene alanına göre gruplar, süreyi toplar, sahnesizleri ayırır', () => {
    const s = sekanslaraAyir(SB.shots as never);
    expect(s).toHaveLength(2);
    expect(s[0]).toMatchObject({ sureSn: 12, planIdleri: ['P01', 'P02'], kapak: '03_previz/keyframes/P01.png' });
    expect(s[1]!.kapak).toBeNull();
    expect(sekanslaraAyir([plan('X', null, 3)] as never)[0]!.baslik).toContain('Sahnesiz');
  });
});

describe('AnimatikHub', () => {
  it('sekans listesini ve toplam süreyi gösterir', async () => {
    kur();
    render(<AnimatikHub slug="f" />);
    expect(await screen.findAllByRole('option')).toHaveLength(2);
    expect(screen.getByText('00:16')).toBeInTheDocument();
    expect(screen.getByText('24 fps')).toBeInTheDocument();
  });

  it('Animatiği üret zoom ve müzik yoluyla POST eder', async () => {
    const mock = kur();
    render(<AnimatikHub slug="f" />);
    await screen.findAllByRole('option');
    fireEvent.click(within(screen.getByRole('radiogroup', { name: 'Kamera yakınlaştırma' })).getByRole('radio', { name: '1.10' }));
    fireEvent.click(screen.getByRole('radio', { name: '06_ses/muzik/MX_tam.wav' }));
    fireEvent.click(screen.getByRole('button', { name: 'Animatiği üret' }));
    await waitFor(() => {
      const c = mock.mock.calls.find(([, i]) => i?.method === 'POST');
      expect(String(c![0])).toBe('/api/projects/f/storyboard/animatic');
      expect(JSON.parse(String(c![1]!.body))).toEqual({ zoom: 1.1, muzik_rel_path: '06_ses/muzik/MX_tam.wav' });
    });
  });

  it('animatik yoksa yer tutucu, varsa video ve yeniden üret etiketi', async () => {
    kur();
    const { container, unmount } = render(<AnimatikHub slug="f" />);
    expect(await screen.findByText('Animatik üretilmedi')).toBeInTheDocument();
    expect(container.querySelector('video')).toBeNull();
    unmount();
    kur({ ...SB, animatics: [{ name: 'a.mp4', rel_path: '03_previz/animatic/a.mp4' }] });
    const r = render(<AnimatikHub slug="f" />);
    await screen.findAllByRole('option');
    expect(r.container.querySelector('video[controls]')).not.toBeNull();
    expect(screen.getByRole('button', { name: 'Animatiği yeniden üret' })).toBeInTheDocument();
  });

  it('saltOkunur iken Animatiği üret devre dışı', async () => {
    kur();
    render(<AnimatikHub slug="f" saltOkunur />);
    expect(await screen.findByRole('button', { name: 'Animatiği üret' })).toBeDisabled();
  });

  it('keyframe olmayan sekans için bozuk img çizmez', async () => {
    kur({ ...SB, shots: [plan('P09', 3, 5, { keyframe: null })] });
    const { container } = render(<AnimatikHub slug="f" />);
    await screen.findAllByRole('option');
    expect(container.querySelector('.hub-planliste img')).toBeNull();
  });

  it('plansız filmde yer tutucu', async () => {
    kur({ ...SB, shots: [] });
    render(<AnimatikHub slug="f" />);
    expect(await screen.findByText('Henüz plan yok')).toBeInTheDocument();
  });

  it('/storyboard 500 iken hata, sol sütun okunamadı der, Gelişmiş açılır', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(json({ detail: 'sb patladı' }, 500));
    render(<AnimatikHub slug="f" />);
    expect(await screen.findByText(/sb patladı/)).toBeInTheDocument();
    expect(screen.getByText('Sekanslar okunamadı')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', { name: 'Gelişmiş' }));
    expect(screen.getByRole('region', { name: 'Animatik çalışma alanı' })).toBeInTheDocument();
  });
});

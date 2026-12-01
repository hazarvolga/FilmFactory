import { render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { StoryboardView } from './StoryboardView';

const SHOT = {
  id: 'sc01_sh01', scene: 1, priority: 'ESSENTIAL', engine: 'blender', purpose: '01. Yaklaşan Kamera', size: 'Wide shot', angle: 'eye level',
  move: 'slow push in', duration_s: 5, keyframe: null, candidates: [], gates: { bakis_yonu: false, anatomi: false, fizik: false },
  latest_kod_mp4: null, kod_take_count: 0, props: [], characters: [], location: '',
};

function kur(shotOverride: Record<string, unknown>) {
  const sb = {
    slug: 'demo', aspect: '16:9', aspect_specs: { keyframe_res: '1344x768', master_res: '3840x2160' }, fps: 24,
    shots: [{ ...SHOT, ...shotOverride }], boards: [], animatics: [], continuity_options: { locations: [], objects: [], characters: [] },
  };
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
    const url = String(input);
    const cevap = (b: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(b) }) as Response;
    if (url.endsWith('/storyboard')) return cevap(sb);
    if (url.endsWith('/intent')) return cevap({ zorunlu: false, shots: [], niyet_gate: null });
    return cevap({});
  }));
  render(<StoryboardView slug="demo" notify={vi.fn()} />);
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('Storyboard kartı: Blender take', () => {
  it('gerçek Blender take varsa "çekim yok" yerine videoyu ve take sayısını gösterir', async () => {
    kur({ latest_blender_mp4: '04_cekim/takes/sc01_sh01__blender__20261201_033032.mp4', blender_take_count: 2 });
    expect(await screen.findByText(/sc01_sh01__blender__20261201_033032\.mp4 \(2 Blender take\)/)).toBeTruthy();
    expect(screen.queryByText('Henüz Blender çekimi yok')).toBeNull();
    expect(screen.queryByText('Blender çekimi bekleniyor')).toBeNull();
    expect(document.querySelector('video')?.getAttribute('src')).toContain('sc01_sh01__blender__20261201_033032.mp4');
  });

  it('take yoksa Blender çekimi beklendiğini söyler', async () => {
    kur({ latest_blender_mp4: null, blender_take_count: 0 });
    expect(await screen.findByText('Henüz Blender çekimi yok')).toBeTruthy();
    expect(screen.getByText('Blender çekimi bekleniyor')).toBeTruthy();
  });
});

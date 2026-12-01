import { render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { StoryboardView } from './StoryboardView';

const plan = (id: string, gecis = '') => ({
  id, scene: 1, priority: 'ESSENTIAL', engine: 'blender', purpose: id, size: 'Wide shot', angle: 'eye level', move: 'slow push in', duration_s: 5,
  keyframe: null, candidates: [], gates: { bakis_yonu: false, anatomi: false, fizik: false }, latest_kod_mp4: null, kod_take_count: 0,
  latest_blender_mp4: null, blender_take_count: 0, props: [], characters: [], location: '', gecis,
});

function kur(shots: unknown[]) {
  const sb = { slug: 'demo', aspect: '16:9', aspect_specs: { keyframe_res: '1344x768', master_res: '3840x2160' }, fps: 24, shots, boards: [], animatics: [],
    continuity_options: { locations: [], objects: [], characters: [] } };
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

describe('Storyboard: plan başına geçiş seçimi', () => {
  it('ilk planda geçiş seçici yok, sonraki planlarda var ve mevcut değeri gösterir', async () => {
    kur([plan('sc01_sh01'), plan('sc01_sh02', 'kesme')]);
    await screen.findByLabelText('sc01_sh02 önceki plana geçiş');
    expect(screen.queryByLabelText('sc01_sh01 önceki plana geçiş')).toBeNull();
    const grup = screen.getByLabelText('sc01_sh02 önceki plana geçiş');
    expect(within(grup).getByRole('button', { name: 'Kesme' })).toHaveAttribute('aria-pressed', 'true');
  });

  it('tek plan varsa geçiş seçici hiç gösterilmez', async () => {
    kur([plan('sc01_sh01')]);
    await screen.findByText('Henüz Blender çekimi yok');
    expect(screen.queryByText('Önceki plana geçiş')).toBeNull();
  });
});

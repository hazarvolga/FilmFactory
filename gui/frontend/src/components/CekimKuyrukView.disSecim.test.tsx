import { render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { CekimKuyrukView } from './CekimKuyrukView';
import type { ProjectState } from '../types';

const STATE = { slug: 'demo', title: 'Demo', aspect: '16:9', aspect_specs: { keyframe_res: '1344x768', master_res: '3840x2160' }, fps: 24, territory: ['TR'],
  h3_lisans_kabul: true, gui_stages: [], skipped_stages: [], gpu_hours_total: 0, brief_gate_error: '', h3_gate_error: '' } as unknown as ProjectState;

const SB = { slug: 'demo', aspect: '16:9', aspect_specs: STATE.aspect_specs, fps: 24, boards: [], animatics: [],
  continuity_options: { locations: [], objects: [], characters: [] },
  shots: ['sc01_sh01', 'sc01_sh02', 'sc01_sh03'].map((id) => ({ id, engine: 'h3', purpose: id, candidates: [], props: [], characters: [], location: '' })) };

function sahteFetch() {
  const f = vi.fn(async (input: string | URL) => {
    const url = String(input);
    const cevap = (b: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(b) }) as Response;
    if (url.endsWith('/storyboard')) return cevap(SB);
    if (url.endsWith('/dailies')) return cevap({ groups: [] });
    if (url.includes('/api/queue')) return cevap({ items: [], pending_minutes: 0 });
    if (url.endsWith('/kapilar')) return cevap({ durum: 'ok', hazir: true, ...Object.fromEntries(['script_gate', 'look_gate', 'production_gate', 'editorial_gate'].map((k) => [k, { durum: 'ok', maddeler: [], blok_sayisi: 0, uyari_sayisi: 0, ok_sayisi: 1 }])) });
    if (url.includes('quality-policy')) return cevap({ prova_katman: 'kilit', prova_adim: 8 });
    if (url.includes('cloud-apis')) return cevap({ providers: [] });
    return cevap({});
  });
  vi.stubGlobal('fetch', f);
  return f;
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('CekimKuyrukView disSecim', () => {
  it('n değişince plan seçimi dışarıdan yazılır; hiçbir çekim isteği gitmez', async () => {
    const f = sahteFetch();
    const props = { slug: 'demo', projectState: STATE, telemetry: null, notify: vi.fn() };
    const { rerender } = render(<CekimKuyrukView {...props} />);
    const alan = await screen.findByRole('textbox', { name: 'Yalnız belirli planlar' });
    expect(alan).toHaveValue('');
    rerender(<CekimKuyrukView {...props} disSecim={{ planlar: ['sc01_sh01', 'sc01_sh02'], n: 1 }} />);
    await waitFor(() => expect(alan).toHaveValue('sc01_sh01,sc01_sh02'));
    expect(await screen.findByText('2 plan seçili')).toBeInTheDocument();
    const shoot = f.mock.calls.filter(([u]) => String(u).includes('/shoot/'));
    expect(shoot).toHaveLength(0);
  });

  it('aynı n ile yeniden render seçimi ezmez', async () => {
    sahteFetch();
    const props = { slug: 'demo', projectState: STATE, telemetry: null, notify: vi.fn() };
    const { rerender } = render(<CekimKuyrukView {...props} disSecim={{ planlar: ['sc01_sh03'], n: 2 }} />);
    const alan = await screen.findByRole('textbox', { name: 'Yalnız belirli planlar' });
    await waitFor(() => expect(alan).toHaveValue('sc01_sh03'));
    rerender(<CekimKuyrukView {...props} disSecim={{ planlar: ['sc01_sh01'], n: 2 }} />);
    expect(alan).toHaveValue('sc01_sh03');
  });
});

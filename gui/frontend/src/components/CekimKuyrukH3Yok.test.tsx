import { render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { CekimKuyrukView } from './CekimKuyrukView';
import type { ProjectState } from '../types';

const STATE = { slug: 'demo', title: 'Demo', aspect: '16:9', aspect_specs: { keyframe_res: '1344x768', master_res: '3840x2160' }, fps: 24, territory: ['TR'],
  h3_lisans_kabul: false, gui_stages: [], skipped_stages: [], gpu_hours_total: 0, brief_gate_error: '', h3_gate_error: '' } as unknown as ProjectState;

function kur(motorlar: string[]) {
  const sb = { slug: 'demo', aspect: '16:9', aspect_specs: STATE.aspect_specs, fps: 24, boards: [], animatics: [],
    continuity_options: { locations: [], objects: [], characters: [] },
    shots: motorlar.map((m, i) => ({ id: `sc01_sh0${i + 1}`, engine: m, purpose: `Plan ${i + 1}`, candidates: [], props: [], characters: [], location: '' })) };
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
    const url = String(input);
    const cevap = (b: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(b) }) as Response;
    if (url.endsWith('/storyboard')) return cevap(sb);
    if (url.endsWith('/dailies')) return cevap({ groups: [] });
    if (url.includes('/api/queue')) return cevap({ items: [], pending_minutes: 0 });
    if (url.endsWith('/kapilar')) return cevap({ durum: 'ok', hazir: true, ...Object.fromEntries(['script_gate', 'look_gate', 'production_gate', 'editorial_gate'].map((k) => [k, { durum: 'ok', maddeler: [], blok_sayisi: 0, uyari_sayisi: 0, ok_sayisi: 1 }])) });
    if (url.includes('quality-policy')) return cevap({ prova_katman: 'kilit', prova_adim: 8 });
    if (url.includes('cloud-apis')) return cevap({ providers: [] });
    return cevap({});
  }));
  render(<CekimKuyrukView slug="demo" projectState={STATE} telemetry={null} notify={vi.fn()} />);
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('Çekim sayfası: H3 olmayan film', () => {
  it('Blender planlı filmde başlık H3 demez, H3 başlatma denetimleri yerine pilot yönlendirmesi gösterir', async () => {
    kur(['blender', 'blender']);
    expect(await screen.findByRole('heading', { name: 'Çekim ve Gece GPU Kuyruğu' })).toBeTruthy();
    const panel = await screen.findByTestId('h3-yok-paneli');
    expect(panel).toHaveTextContent('H3 planı yok');
    expect(panel).toHaveTextContent('Durak 2');
    expect(panel).toHaveTextContent('Tek bir planı "Niyet & Storyboard" adımında planı açıp "Blender ile çek" düğmesiyle çekebilirsiniz.');
    expect(screen.queryByRole('button', { name: /Süre Bütçesini Hesapla/ })).toBeNull();
    expect(screen.queryByText('Yerel Çekim (MiniMax H3)')).toBeNull();
  });

  it('H3 planı varsa eski başlık ve H3 denetimleri durur', async () => {
    kur(['blender', 'h3']);
    expect(await screen.findByRole('heading', { name: 'Çekim (MiniMax H3) ve Gece GPU Kuyruğu' })).toBeTruthy();
    expect(await screen.findByRole('button', { name: /Süre Bütçesini Hesapla/ })).toBeTruthy();
    expect(screen.queryByTestId('h3-yok-paneli')).toBeNull();
  });
});

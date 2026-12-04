import { render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { CekimEskiKuyruk } from './CekimEskiKuyruk';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

const STATE = {
  slug: 'f', title: 'F', aspect: '16:9', fps: 24, territory: [],
  aspect_specs: { master_res: '3840x2160', keyframe_res: '1344x768', keyframe_orta_res: '960x544', keyframe_taslak_res: '640x384' },
};
const TEL = {
  ts: '2026-12-03T12:00:00',
  ram: { total_gb: 48, used_gb: 40, available_gb: 8, mlx_serve_rss_gb: 12, mlx_serve_pid: 1, h3_preflight_ok: false, h3_warning: 'bos RAM dusuk' },
  mlx_serve: { url: 'http://127.0.0.1:11234', online: true, model_count: 1, models: [], ace_step_fsq_available: false },
  gpu: { busy: false, external_sd_cli_running: false, external_process: null, active_job_id: null, active_job_label: null },
};

afterEach(() => vi.restoreAllMocks());

describe('CekimEskiKuyruk · eski Çekim kartları (K7.1, K7.2)', () => {
  it('proje durumu ve telemetriyi okuyup eski çekim görünümünü kartlarıyla gösterir', async () => {
    const fetchMock = vi.fn<typeof fetch>((input) => {
      const url = String(input);
      if (url === '/api/projects/f/state') return Promise.resolve(jsonResponse(STATE));
      if (url === '/api/system/telemetry') return Promise.resolve(jsonResponse(TEL));
      if (url === '/api/projects/f/storyboard') return Promise.resolve(jsonResponse({ slug: 'f', aspect: '16:9', fps: 24, shots: [] }));
      if (url === '/api/queue') return Promise.resolve(jsonResponse({ items: [], pending_minutes: 0 }));
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<CekimEskiKuyruk slug="f" />);
    expect(await screen.findByText('MLX Modellerini Boşalt ve Tekrar Kontrol Et')).toBeInTheDocument();
    expect(screen.getByText('Bulut Video Çekimi')).toBeInTheDocument();
  });
});

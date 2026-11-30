import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { KurulumPage } from './KurulumPage';
import type { TelemetryData } from '../types';

const TELEMETRI = {
  ts: 'x',
  ram: { total_gb: 48, used_gb: 20, available_gb: 28, mlx_serve_rss_gb: 5.5, mlx_serve_pid: 1, h3_preflight_ok: true, h3_warning: null },
  mlx_serve: { url: 'http://127.0.0.1:11234', online: true, model_count: 0, models: [], ace_step_fsq_available: false },
  gpu: { busy: false, external_sd_cli_running: false, external_process: null, active_job_id: null, active_job_label: null },
} as unknown as TelemetryData;

function kur(unload: Record<string, unknown>) {
  const notify = vi.fn();
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
    const url = String(input);
    const cevap = (b: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(b) }) as Response;
    if (url.endsWith('/mlx/unload')) return cevap(unload);
    if (url.endsWith('/quality-policy')) return cevap({ prova_katman: 'kilit', prova_adim: 6, final_katman: 'kilit', final_adim: 8 });
    return cevap({});
  }));
  render(<KurulumPage telemetry={TELEMETRI} notify={notify} onDone={vi.fn()} />);
  return notify;
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('RAM / Modelleri Boşalt sonucu (F15)', () => {
  it('serbest kalan GB gösterilir, uyarı kutusu yoktur', async () => {
    const notify = kur({ count: 1, mlx_rss_before_gb: 6.2, mlx_rss_after_gb: 0.7, mlx_rss_freed_gb: 5.5, bellek_serbest_birakilmadi: false });
    await userEvent.click(await screen.findByRole('button', { name: 'RAM / Modelleri Boşalt' }));
    expect((await screen.findByTestId('unload-sonuc')).textContent).toContain('5,5 GB serbest kaldı');
    expect(screen.queryByTestId('unload-ipucu')).toBeNull();
    expect(notify).toHaveBeenCalledWith(expect.stringContaining('5,5 GB serbest kaldı'));
  });

  it('bellek_serbest_birakilmadi ise ipucu sarı uyarı kutusunda gösterilir', async () => {
    kur({ count: 0, mlx_rss_before_gb: 5.5, mlx_rss_after_gb: 5.5, mlx_rss_freed_gb: 0, bellek_serbest_birakilmadi: true, mlx_rss_held_gb: 5.5, bellek_ipucu: 'MLX-Serve uygulamasını kapatıp açın.' });
    await userEvent.click(await screen.findByRole('button', { name: 'RAM / Modelleri Boşalt' }));
    const ipucu = await screen.findByTestId('unload-ipucu');
    expect(ipucu.textContent).toBe('MLX-Serve uygulamasını kapatıp açın.');
    expect(ipucu.className).toContain('banner-warn');
    expect(ipucu.className).not.toContain('danger');
    expect(screen.getByTestId('unload-sonuc').textContent).toContain('5,5 GB tutuyor');
  });
});

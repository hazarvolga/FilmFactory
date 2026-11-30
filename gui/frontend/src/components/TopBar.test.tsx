import { render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { TopBar } from './TopBar';
import type { TelemetryData } from '../types';

function makeTelemetry(gpuOverrides: Partial<TelemetryData['gpu']> = {}): TelemetryData {
  return {
    ts: '2026-11-29T19:00:00Z',
    ram: {
      total_gb: 48,
      used_gb: 20,
      available_gb: 28,
      mlx_serve_rss_gb: 6,
      mlx_serve_pid: 1234,
      h3_preflight_ok: true,
      h3_warning: null,
    },
    mlx_serve: {
      url: 'http://127.0.0.1:11234',
      online: true,
      model_count: 1,
      models: [{ id: 'qwen', state: 'loaded', capabilities: ['chat'] }],
      ace_step_fsq_available: true,
    },
    gpu: {
      busy: false,
      external_sd_cli_running: false,
      external_process: null,
      active_job_id: null,
      active_job_label: null,
      active_kind: null,
      waiters: 0,
      elapsed_s: 0,
      ...gpuOverrides,
    },
  };
}

const baseProps = {
  route: { page: 'pano' as const },
  projects: [],
  jobs: [],
  detail: false,
  onToggleDetail: vi.fn(),
  onNavigate: vi.fn(),
  onOpenJobs: vi.fn(),
};

beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => ({
      ok: true,
      status: 200,
      text: async () => JSON.stringify({ sinema_version: '2.0.0' }),
    }) as Response),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('TopBar MLX/GPU meşgul göstergesi', () => {
  it('GPU boşken detail-only sınıfını korur ve GPU uygun yazar', () => {
    render(<TopBar {...baseProps} telemetry={makeTelemetry({ busy: false })} />);
    const label = screen.getByText('GPU uygun');
    const pill = label.closest('.telemetry-pill');
    expect(pill).toHaveClass('detail-only');
    expect(pill?.querySelector('.dot')).toHaveClass('dot-sage');
  });

  it('MLX meşgulken detail-only sınıfını kaldırır ve AI meşgul etiketi ile sıra sayısını gösterir', () => {
    render(
      <TopBar
        {...baseProps}
        telemetry={makeTelemetry({
          busy: true,
          active_kind: 'mlx',
          active_job_label: 'Süreklilik önerisi',
          waiters: 2,
          elapsed_s: 12,
        })}
      />,
    );
    const label = screen.getByText('AI meşgul: Süreklilik önerisi (+2 sırada)');
    const pill = label.closest('.telemetry-pill');
    expect(pill).not.toHaveClass('detail-only');
    expect(pill?.querySelector('.dot')).toHaveClass('dot-amber');
  });

  it('GPU meşgulken detail-only sınıfını kaldırır ve GPU meşgul etiketi gösterir', () => {
    render(
      <TopBar
        {...baseProps}
        telemetry={makeTelemetry({
          busy: true,
          active_kind: 'gpu',
          active_job_label: 'MiniMax H3 Çekim',
          waiters: 1,
          elapsed_s: 45,
        })}
      />,
    );
    const label = screen.getByText('GPU meşgul: MiniMax H3 Çekim (+1 sırada)');
    const pill = label.closest('.telemetry-pill');
    expect(pill).not.toHaveClass('detail-only');
    expect(pill?.querySelector('.dot')).toHaveClass('dot-crimson');
  });

  it('waiters 0 iken sırada ekini göstermez', () => {
    render(
      <TopBar
        {...baseProps}
        telemetry={makeTelemetry({
          busy: true,
          active_kind: 'mlx',
          active_job_label: 'Brief doldurma',
          waiters: 0,
        })}
      />,
    );
    expect(screen.getByText('AI meşgul: Brief doldurma')).toBeInTheDocument();
  });
});

describe('TopBar sağlık rozeti', () => {
  it('503 gövdesini okuyup hatalı rozeti ve sorun sayısını gösterir', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: false,
      status: 503,
      text: async () => JSON.stringify({ status: 'error', issues: ['sinema.py not found', 'ffmpeg unavailable'], sinema_version: '2.0.0' }),
    }) as Response));
    render(<TopBar {...baseProps} telemetry={makeTelemetry()} />);
    const badge = await screen.findByTestId('health-badge');
    expect(badge).toHaveTextContent('Sistem hatalı (2 sorun)');
    expect(badge).not.toHaveClass('detail-only');
    expect(badge.querySelector('.dot')).toHaveClass('dot-crimson');
    expect(badge).toHaveAttribute('title', 'sinema.py not found\nffmpeg unavailable');
  });

  it('degraded durumda amber rozet gösterir; ok durumda detay moduna saklar', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: true, status: 200,
      text: async () => JSON.stringify({ status: 'degraded', issues: ['ffmpeg unavailable'], sinema_version: '2.0.0' }),
    }) as Response));
    const { unmount } = render(<TopBar {...baseProps} telemetry={makeTelemetry()} />);
    expect((await screen.findByTestId('health-badge')).querySelector('.dot')).toHaveClass('dot-amber');
    unmount();
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: true, status: 200, text: async () => JSON.stringify({ status: 'ok', issues: [], sinema_version: '2.0.0' }),
    }) as Response));
    render(<TopBar {...baseProps} telemetry={makeTelemetry()} />);
    await waitFor(() => expect(screen.getByTestId('health-badge')).toHaveClass('detail-only'));
  });
});

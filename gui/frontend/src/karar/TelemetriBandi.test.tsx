import { act, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { TelemetriBandi } from './TelemetriBandi';

type Dinleyici = (ev: MessageEvent) => void;

class SahteKaynak {
  static son: SahteKaynak | null = null;
  dinleyiciler = new Map<string, Dinleyici>();
  kapandi = false;
  constructor(public url: string) {
    SahteKaynak.son = this;
  }
  addEventListener(ad: string, f: Dinleyici) {
    this.dinleyiciler.set(ad, f);
  }
  close() {
    this.kapandi = true;
  }
  yayinla(veri: unknown) {
    this.dinleyiciler.get('telemetry')?.({ data: JSON.stringify(veri) } as MessageEvent);
  }
}

const ORNEK = {
  ram: { total_gb: 48, used_gb: 16, available_gb: 32.4, mlx_serve_rss_gb: 1.2, h3_preflight_ok: true },
  mlx_serve: { url: 'http://127.0.0.1:11234', online: true, model_count: 2, models: [] },
  gpu: { busy: false },
};

afterEach(() => {
  vi.unstubAllGlobals();
  SahteKaynak.son = null;
});

describe('TelemetriBandi (KÇ.1)', () => {
  it('akıştan gelen RAM, MLX ve GPU durumunu canlı gösterir; kapanınca akışı kapatır', () => {
    vi.stubGlobal('EventSource', SahteKaynak);
    const { unmount } = render(<TelemetriBandi />);
    expect(screen.getByText('Bellek...')).toBeInTheDocument();
    act(() => SahteKaynak.son!.yayinla(ORNEK));
    expect(screen.getByText('Boş 32.4 / 48 GB')).toBeInTheDocument();
    expect(screen.getByText('MLX açık')).toBeInTheDocument();
    expect(screen.getByText('GPU uygun')).toBeInTheDocument();
    act(() => SahteKaynak.son!.yayinla({ ...ORNEK, gpu: { busy: true, active_job_label: 'H3 çekim' } }));
    expect(screen.getByText('GPU meşgul: H3 çekim')).toBeInTheDocument();
    unmount();
    expect(SahteKaynak.son!.kapandi).toBe(true);
  });
});

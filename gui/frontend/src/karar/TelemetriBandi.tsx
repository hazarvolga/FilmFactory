import { useEffect, useState, type JSX } from 'react';
import { telemetriOku, type TelemetriYaniti } from './api';

const YEDEK_OKUMA_MS = 3000;

function gpuMetni(t: TelemetriYaniti | null): string {
  if (!t?.gpu.busy) return 'GPU uygun';
  const ad = t.gpu.external_process || t.gpu.active_job_label || 'sd-cli';
  return `GPU meşgul: ${ad}`;
}

/**
 * Üst şerit canlı telemetri bandı (KÇ.1): boş/toplam bellek, MLX-Serve, GPU. Akış (`/api/system/telemetry/stream`)
 * örnekleri geldikçe tazelenir; akış yoksa ya da ilk örnek gecikirse tek seferlik okumaya düşer.
 */
export function TelemetriBandi(): JSX.Element {
  const [t, setT] = useState<TelemetriYaniti | null>(null);

  useEffect(() => {
    let canli = true;
    let kaynak: EventSource | null = null;
    if (typeof EventSource !== 'undefined') {
      kaynak = new EventSource('/api/system/telemetry/stream');
      kaynak.addEventListener('telemetry', (ev) => {
        try {
          const veri = JSON.parse((ev as MessageEvent<string>).data) as TelemetriYaniti;
          if (canli && veri?.ram && veri.gpu) setT(veri);
        } catch {
          // bozuk örnek: önceki değer kalır
        }
      });
    }
    const yedek = window.setTimeout(() => {
      telemetriOku()
        .then((v) => {
          if (canli) setT((onceki) => onceki ?? (v?.ram && v.gpu ? v : null));
        })
        .catch(() => undefined);
    }, YEDEK_OKUMA_MS);
    return () => {
      canli = false;
      window.clearTimeout(yedek);
      kaynak?.close();
    };
  }, []);

  const ram = t?.ram;
  const mlx = t?.mlx_serve;
  return (
    <div className="row telemetri-bandi" role="status" aria-label="Canlı bellek ve GPU durumu">
      <span className={`rozet ${ram ? (ram.h3_preflight_ok ? 'ok' : 'bad') : ''}`} title={ram?.h3_warning || 'Birleşik bellek'}>
        {ram ? `Boş ${ram.available_gb.toFixed(1)} / ${ram.total_gb.toFixed(0)} GB` : 'Bellek...'}
      </span>
      <span className={`rozet ${mlx ? (mlx.online ? 'ok' : 'bad') : ''}`} title={mlx?.url || ''}>
        {mlx ? (mlx.online ? 'MLX açık' : 'MLX kapalı') : 'MLX...'}
      </span>
      <span className={`rozet ${t ? (t.gpu.busy ? 'bad' : 'ok') : ''}`}>{gpuMetni(t)}</span>
    </div>
  );
}

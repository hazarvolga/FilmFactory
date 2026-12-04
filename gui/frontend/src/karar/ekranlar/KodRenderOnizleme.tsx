import type { JSX } from 'react';

export interface KodRenderDryRun {
  plan?: string | null;
  ok?: boolean;
  estimate?: string;
  confirm_token?: string | null;
  stderr?: string;
}

interface Props {
  onizleme: KodRenderDryRun;
  mesgul: boolean;
  onBaslat: () => void;
  onVazgec: () => void;
}

/** Paket1 G1: kod render denetim kartı. İş yalnız "Render’ı başlat" ile ve dry-run belirteciyle başlar. */
export function KodRenderOnizleme({ onizleme, mesgul, onBaslat, onVazgec }: Props): JSX.Element {
  const hedef = onizleme.plan ? onizleme.plan : 'Toplu';
  return (
    <div className="alt-kart card">
      <div className="panel-baslik">
        <strong>Kod Render Önizlemesi ({hedef})</strong>
      </div>
      {onizleme.estimate && <div className="kucuk mono muted">{onizleme.estimate}</div>}
      {!onizleme.confirm_token && (
        <div className="uyari-kutu bad-kutu">{onizleme.stderr?.trim() || 'Denetim onay belirteci döndürmedi.'}</div>
      )}
      <div className="row">
        <button type="button" className="btn main small" disabled={!onizleme.confirm_token || mesgul} onClick={onBaslat}>
          Render’ı başlat
        </button>
        <button type="button" className="btn ghost small" onClick={onVazgec}>
          Vazgeç
        </button>
      </div>
    </div>
  );
}

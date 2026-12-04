import { useState } from 'react';
import { apiFetch, isBusyConflictError } from '../../api';
import { useJobSubscription } from '../../hooks/useJob';
import { sonHataSatiri } from '../../lib/sonHataSatiri';

interface Props {
  slug: string;
  shotId: string;
  notify: (msg: string) => void;
  reload: () => void;
  onJobStarted?: (jobId: string) => void;
  /** Plana bağlı en az bir .glb var mı (true), hiç yok mu (false), bilinmiyor mu (null/undefined: sunucu karar verir). */
  glbVar?: boolean | null;
  sahneDurumu?: string;
}

const GLB_YOK = 'Bu plana bağlı .glb 3B model yok. Önce Kadro ve mekânlar adımında bir nesneye ya da mekâna .glb ekleyip plana bağlayın.';

/** Two-step Blender first+last frame render (dry-run token, then director's second click) -> FLUX paint -> binds keyframe & end_keyframe. */
export function BlenderKeyframesButton({ slug, shotId, notify, reload, onJobStarted, glbVar, sahneDurumu }: Props) {
  const [running, setRunning] = useState(false);
  const [lastSeed, setLastSeed] = useState<number | null>(null);
  const [busyNotice, setBusyNotice] = useState<string | null>(null);
  const jobSub = useJobSubscription();

  const [onKontrol, setOnKontrol] = useState<{ seed: number; token: string; tahmin: string } | null>(null);
  const url = `/api/projects/${slug}/shots/${shotId}/blender-keyframes`;

  const hataGoster = (err: unknown, varsayilan: string) => {
    if (isBusyConflictError(err)) setBusyNotice(err.message);
    else notify(err instanceof Error ? err.message : varsayilan);
  };

  /** 1. tık: yalnız ön kontrol (dry_run); GPU işi başlamaz, belirteç ve tahmin gelir. */
  const denetle = async () => {
    setBusyNotice(null);
    setOnKontrol(null);
    const freshSeed = Math.floor(100 + Math.random() * 9899);
    try {
      const res = await apiFetch<{ confirm_token?: string | null; tahmin?: string }>(url, {
        method: 'POST',
        body: JSON.stringify({ seed: freshSeed, dry_run: true }),
      });
      if (!res.confirm_token) {
        notify(`${shotId}: ön kontrol onay belirteci vermedi; 3B kare başlatılamaz.`);
        return;
      }
      setOnKontrol({ seed: freshSeed, token: res.confirm_token, tahmin: res.tahmin ?? '' });
    } catch (err) {
      hataGoster(err, '3B ilk+son kare ön kontrolü yapılamadı');
    }
  };

  /** 2. tık: yönetmen onayıyla, ön kontrol belirteciyle GPU işini başlatır. */
  const run = async () => {
    if (!onKontrol) return;
    const { seed: freshSeed, token } = onKontrol;
    setOnKontrol(null);
    setRunning(true);
    setLastSeed(freshSeed);
    try {
      const res = await apiFetch<{ job_id: string }>(url, {
        method: 'POST',
        body: JSON.stringify({ seed: freshSeed, confirm_token: token }),
      });
      onJobStarted?.(res.job_id);
      notify(`${shotId}: Blender 3B ilk+son kare çiziliyor ve yeni varyasyonla (seed ${freshSeed}) boyanıyor...`);
      const satirlar: string[] = [];
      jobSub.subscribe(res.job_id, (ev) => {
        if (ev.type === 'log' && typeof ev.line === 'string') satirlar.push(ev.line);
        if (ev.type === 'done' || ev.type === 'error') {
          setRunning(false);
          if (ev.exit_code === 0) {
            notify(`${shotId}: Yeni 3B ilk+son kare hazır (seed ${freshSeed}).`);
            reload();
          } else {
            const neden = sonHataSatiri(satirlar);
            notify(neden
              ? `${shotId}: 3B ilk+son kare üretilemedi: ${neden}`
              : `${shotId}: 3B ilk+son kare üretimi başarısız (kod ${ev.exit_code ?? '?'}). Günlüğe bakın.`);
          }
        }
      });
    } catch (err) {
      setRunning(false);
      hataGoster(err, '3B ilk+son kare başlatılamadı');
    }
  };

  return (
    <div className="shot-detail-section">
      <div className="sidebar-label">3B Blockout → FLUX İlk + Son Kare</div>
      <p className="hint" style={{ marginBottom: 6 }}>
        Her tıklamada yeni seed ile taze ilk+son kare üretir; eski görseller önbelleğe takılmaz ve aday listesinde saklanır.
      </p>
      {busyNotice && (
        <div className="banner-warn" role="status" style={{ marginBottom: 6 }}>
          <span>{busyNotice}</span>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setBusyNotice(null)}>Kapat</button>
        </div>
      )}
      {onKontrol && !running && onKontrol.tahmin && (
        <p className="hint" role="status" style={{ marginBottom: 6 }}>{onKontrol.tahmin}</p>
      )}
      {glbVar === false && (
        <p className="hint warn-text" style={{ marginBottom: 6 }}>
          {sahneDurumu === 'eskimiş' || sahneDurumu === 'denetlenemedi'
            ? 'Plan sahnesini kontrol edip güncelleyin.'
            : GLB_YOK}{' '}
          <a href={`#/film/${encodeURIComponent(slug)}/kimlikler`}>Kadro ve mekânlar adımına git</a>
        </p>
      )}
      <div className="actions-row" style={{ gap: 8 }}>
        <button type="button" className="btn btn-sm btn-accent" disabled={running || glbVar === false} onClick={denetle}>
          {running ? `3B + FLUX üretiliyor (seed ${lastSeed})...` : 'Yeni 3B İlk + Son Kare Üret'}
        </button>
        {onKontrol && !running && (
          <button type="button" className="btn btn-sm btn-primary" onClick={run}>3B kareleri başlat</button>
        )}
        {running && (
          <span className="preview-loading-track"><span className="preview-loading-bar" /></span>
        )}
      </div>
    </div>
  );
}

import { useState } from 'react';
import { apiFetch, isBusyConflictError } from '../../api';
import { useJobSubscription } from '../../hooks/useJob';

interface Props {
  slug: string;
  shotId: string;
  notify: (msg: string) => void;
  reload: () => void;
  onJobStarted?: (jobId: string) => void;
  /** Plana bağlı en az bir .glb var mı (true), hiç yok mu (false), bilinmiyor mu (null/undefined: sunucu karar verir). */
  glbVar?: boolean | null;
}

const GLB_YOK = 'Bu plana bağlı .glb 3B model yok. Önce Görsel dünya > Kadro ve mekânlar bölümünde bir nesneye ya da mekâna .glb ekleyip plana bağlayın.';
const BITTI_SATIRI = /^\[bitti\b/;

/** Son anlamlı günlük satırı: "[bitti · cikis=…]" atlanır, baştaki "HATA: " ayıklanır. */
function sonHataSatiri(satirlar: string[]): string | null {
  const son = [...satirlar].reverse().map((l) => l.trim()).find((l) => l && !BITTI_SATIRI.test(l));
  return son ? son.replace(/^HATA:\s*/, '') || null : null;
}

/** One-click Blender first+last frame render -> FLUX photorealistic paint -> binds keyframe & end_keyframe. */
export function BlenderKeyframesButton({ slug, shotId, notify, reload, onJobStarted, glbVar }: Props) {
  const [running, setRunning] = useState(false);
  const [lastSeed, setLastSeed] = useState<number | null>(null);
  const [busyNotice, setBusyNotice] = useState<string | null>(null);
  const jobSub = useJobSubscription();

  const run = async () => {
    setBusyNotice(null);
    setRunning(true);
    const freshSeed = Math.floor(100 + Math.random() * 9899);
    setLastSeed(freshSeed);
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/shots/${shotId}/blender-keyframes`, {
        method: 'POST',
        body: JSON.stringify({ seed: freshSeed }),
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
      if (isBusyConflictError(err)) {
        setBusyNotice(err.message);
      } else {
        notify(err instanceof Error ? err.message : '3B ilk+son kare başlatılamadı');
      }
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
      {glbVar === false && (
        <p className="hint warn-text" style={{ marginBottom: 6 }}>
          {GLB_YOK}{' '}
          <a href={`#/film/${encodeURIComponent(slug)}/mimari`}>Kadro ve mekânlar bölümüne git</a>
        </p>
      )}
      <div className="actions-row" style={{ gap: 8 }}>
        <button type="button" className="btn btn-sm btn-accent" disabled={running || glbVar === false} onClick={run}>
          {running ? `3B + FLUX üretiliyor (seed ${lastSeed})...` : 'Yeni 3B İlk + Son Kare Üret'}
        </button>
        {running && (
          <span className="preview-loading-track"><span className="preview-loading-bar" /></span>
        )}
      </div>
    </div>
  );
}

import { useState } from 'react';
import { apiFetch, isBusyConflictError } from '../../api';
import { useJobSubscription } from '../../hooks/useJob';

interface Props {
  slug: string;
  shotId: string;
  notify: (msg: string) => void;
  reload: () => void;
  onJobStarted?: (jobId: string) => void;
}

/** One-click Blender first+last frame render -> FLUX photorealistic paint -> binds keyframe & end_keyframe. */
export function BlenderKeyframesButton({ slug, shotId, notify, reload, onJobStarted }: Props) {
  const [running, setRunning] = useState(false);
  const [busyNotice, setBusyNotice] = useState<string | null>(null);
  const jobSub = useJobSubscription();

  const run = async () => {
    setBusyNotice(null);
    setRunning(true);
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/shots/${shotId}/blender-keyframes`, {
        method: 'POST',
        body: JSON.stringify({ seed: 42 }),
      });
      onJobStarted?.(res.job_id);
      notify(`${shotId}: Blender 3B ilk+son kare çiziliyor ve FLUX ile boyanıyor...`);
      jobSub.subscribe(res.job_id, (ev) => {
        if (ev.type === 'done') {
          setRunning(false);
          if (ev.exit_code === 0) {
            notify(`${shotId}: 3B ilk ve son kare hazırlandı (FLF2V).`);
            reload();
          } else {
            notify(`${shotId}: 3B ilk+son kare üretimi başarısız (kod ${ev.exit_code ?? '?'}). Günlüğe bakın.`);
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
        Plana bağlı .glb modelinden Blender kamera açısıyla ilk ve son kareyi çekip FLUX ile fotogerçekçi boyar.
      </p>
      {busyNotice && (
        <div className="banner-warn" role="status" style={{ marginBottom: 6 }}>
          <span>{busyNotice}</span>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setBusyNotice(null)}>Kapat</button>
        </div>
      )}
      <button type="button" className="btn btn-sm btn-accent" disabled={running} onClick={run}>
        {running ? '3B + FLUX üretiliyor...' : '3B’den İlk + Son Kare Üret'}
      </button>
    </div>
  );
}

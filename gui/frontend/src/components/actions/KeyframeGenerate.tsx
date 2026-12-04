import { useEffect, useState } from 'react';
import { useConfirmedJob } from '../../hooks/useJob';
import { ConfirmJobModal } from '../ConfirmJobModal';

interface Props {
  slug: string;
  shotId: string;
  notify: (msg: string) => void;
  onDone: () => void;
  onJobStarted?: (id: string) => void;
  /** Karar Odası: taslak yerine orta veya kilit katmanı seçilebilir (verilmezse eski davranış: taslak). */
  katmanSecimi?: boolean;
}

type Katman = 'taslak' | 'orta' | 'kilit';

function defaultShotSeed(slug: string, shotId: string): number {
  const key = `${slug}:${shotId}`;
  let h = 2166136261;
  for (let i = 0; i < key.length; i += 1) {
    h ^= key.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return 1000 + ((h >>> 0) % 990000);
}

/** Draft keyframe for one shot; deterministic per-shot seed with auto-increment on regenerate. */
export function KeyframeGenerate({ slug, shotId, notify, onDone, onJobStarted, katmanSecimi = false }: Props) {
  const job = useConfirmedJob(notify, onJobStarted);
  const [katman, setKatman] = useState<Katman>('taslak');
  const [seed, setSeed] = useState(() => defaultShotSeed(slug, shotId));
  useEffect(() => {
    setSeed(defaultShotSeed(slug, shotId));
  }, [slug, shotId]);
  return (
    <>
      {katmanSecimi && (
        <select className="input-field kf-katman" aria-label={`${shotId} keyframe katmanı`} value={katman}
          onChange={(e) => setKatman(e.target.value as Katman)}>
          <option value="taslak">Taslak</option>
          <option value="orta">Orta</option>
          <option value="kilit">Kilit</option>
        </select>
      )}
      <button className="btn btn-sm" disabled={job.running}
        onClick={() => job.prepare(`/api/projects/${slug}/keyframes/generate`,
          { shot_id: shotId, katman, seed }, `${shotId} keyframe`)}>
        {job.running ? 'Uretiliyor...' : 'Keyframe uret'}
      </button>
      <ConfirmJobModal pending={job.pending} onCancel={job.cancel}
        onConfirm={() => { setSeed((s) => s + 1); job.confirm(onDone); }} />
    </>
  );
}

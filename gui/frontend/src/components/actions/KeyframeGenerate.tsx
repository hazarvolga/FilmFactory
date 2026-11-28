import { useEffect, useState } from 'react';
import { useConfirmedJob } from '../../hooks/useJob';
import { ConfirmJobModal } from '../ConfirmJobModal';

interface Props {
  slug: string;
  shotId: string;
  notify: (msg: string) => void;
  onDone: () => void;
  onJobStarted?: (id: string) => void;
}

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
export function KeyframeGenerate({ slug, shotId, notify, onDone, onJobStarted }: Props) {
  const job = useConfirmedJob(notify, onJobStarted);
  const [seed, setSeed] = useState(() => defaultShotSeed(slug, shotId));
  useEffect(() => {
    setSeed(defaultShotSeed(slug, shotId));
  }, [slug, shotId]);
  return (
    <>
      <button className="btn btn-sm" disabled={job.running}
        onClick={() => job.prepare(`/api/projects/${slug}/keyframes/generate`,
          { shot_id: shotId, katman: 'taslak', seed }, `${shotId} keyframe`)}>
        {job.running ? 'Uretiliyor...' : 'Keyframe uret'}
      </button>
      <ConfirmJobModal pending={job.pending} onCancel={job.cancel}
        onConfirm={() => { setSeed((s) => s + 1); job.confirm(onDone); }} />
    </>
  );
}

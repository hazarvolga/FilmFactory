import { useState } from 'react';
import { useConfirmedJob } from '../../hooks/useJob';
import { ConfirmJobModal } from '../ConfirmJobModal';

interface Props {
  slug: string;
  shotId: string;
  notify: (msg: string) => void;
  onDone: () => void;
  onJobStarted?: (id: string) => void;
}

/** Draft keyframe for one shot (`sinema.py medya gorsel`, taslak katman); dry run first, then confirm. */
export function KeyframeGenerate({ slug, shotId, notify, onDone, onJobStarted }: Props) {
  const job = useConfirmedJob(notify, onJobStarted);
  const [seed, setSeed] = useState(101);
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

import { useState } from 'react';
import { useJobSubscription } from '../hooks/useJob';
import type { JobSummary } from '../types';

interface Props {
  jobs: JobSummary[];
  onClose: () => void;
  onRefresh: () => void;
}

/** Background jobs of this session, with a live log for the one the director opens. */
export function JobsModal({ jobs, onClose, onRefresh }: Props) {
  const [logs, setLogs] = useState<string[]>([]);
  const { subscribe: subscribeJob } = useJobSubscription();
  const inspect = (jobId: string) => {
    setLogs([`Is gunlugu baglaniyor: ${jobId}...`]);
    subscribeJob(jobId, (ev) => {
      if (ev.line) setLogs((prev) => [...prev.slice(-120), ev.line!]);
      if (ev.type === 'done' || ev.type === 'error') onRefresh();
    });
  };
  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Arka plan isleri">
      <div className="modal">
        <div className="modal-head">
          <strong>Arka plan isleri</strong>
          <button className="btn btn-ghost btn-sm" onClick={onClose}>Kapat</button>
        </div>
        <div className="modal-body">
          <JobList jobs={jobs} onInspect={inspect} />
          {logs.length > 0 && <div className="log-console">{logs.join('\n')}</div>}
        </div>
      </div>
    </div>
  );
}

export function JobList({ jobs, onInspect }: { jobs: JobSummary[]; onInspect?: (id: string) => void }) {
  if (jobs.length === 0) return <p className="hint">Bu oturumda baslatilan is yok.</p>;
  return (
    <div className="queue-list" style={{ maxHeight: 240 }}>
      {jobs.map((j) => (
        <div key={j.job_id} className="queue-row job-row">
          <span className={`gate-chip ${j.status === 'done' ? 'gate-done' : j.status === 'running' ? 'gate-next' : 'gate-skip'}`}>
            {j.status === 'running' ? 'suruyor' : j.status === 'done' ? 'bitti' : j.status === 'error' ? 'hata' : 'durdu'}
          </span>
          <span>{j.command_label}</span>
          <span className="mono">{j.started_at.slice(11, 16)}</span>
          {onInspect && <button className="btn btn-sm" onClick={() => onInspect(j.job_id)}>Gunluk</button>}
        </div>
      ))}
    </div>
  );
}

import { apiFetch, mediaUrl } from '../api';
import { useConfirmedJob } from '../hooks/useJob';
import type { IntentOverview, IntentShot } from '../types';
import { ConfirmJobModal } from './ConfirmJobModal';

interface Props {
  slug: string;
  shot: IntentShot;
  notify: (msg: string) => void;
  onChange: (overview: IntentOverview) => void;
  reload: () => void;
  onJobStarted?: (jobId: string) => void;
}

/** Two-frame shots (darbe, acilis): generate end-frame candidates, pick one as `end_keyframe`. */
export function EndFramePicker({ slug, shot, notify, onChange, reload, onJobStarted }: Props) {
  const job = useConfirmedJob(notify, onJobStarted);
  const base = `/api/projects/${slug}/shots/${shot.id}`;

  const select = async (rel: string) => {
    try {
      onChange(await apiFetch<IntentOverview>(`${base}/end-keyframe`, {
        method: 'PATCH', body: JSON.stringify({ rel_path: rel }),
      }));
      notify(`${shot.id}: bitis karesi secildi.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Bitis karesi secilemedi');
    }
  };

  return (
    <section className="panel" aria-label={`${shot.id} bitis karesi`}>
      <div className="panel-title">
        <span>Bitis karesi</span>
        <span className={`gate-badge ${shot.end_keyframe ? 'pass' : 'flag'}`}>
          {shot.end_keyframe ? 'Secildi' : 'Gerekli'}
        </span>
      </div>
      <p className="hint">Bu plan iki kareyle cekilir: model ilk kareden son kareye gider.</p>
      {shot.end_candidates.length > 0 ? (
        <div className="candidates-grid">
          {shot.end_candidates.map((rel) => (
            <button key={rel} className={`cand-card ${rel === shot.end_keyframe ? 'selected' : ''}`}
              onClick={() => select(rel)} aria-pressed={rel === shot.end_keyframe}>
              <img src={mediaUrl(slug, rel)} alt={rel.split('/').pop()} loading="lazy" />
              <span className="mono">{rel.split('/').pop()}</span>
            </button>
          ))}
        </div>
      ) : (
        <p className="hint">Henuz bitis karesi adayi yok.</p>
      )}
      <div className="actions-row" style={{ marginTop: 10 }}>
        <button className="btn" disabled={job.running}
          onClick={() => job.prepare(`${base}/end-keyframe/generate`, { aday: 2 }, `${shot.id} bitis karesi`)}>
          {job.running ? 'Uretiliyor...' : 'Bitis karesi adayi uret'}
        </button>
      </div>
      {job.log.length > 0 && <div className="log-console">{job.log.join('\n')}</div>}
      <ConfirmJobModal pending={job.pending} onCancel={job.cancel} onConfirm={() => job.confirm(reload)} />
    </section>
  );
}

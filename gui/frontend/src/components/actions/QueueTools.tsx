import { useState } from 'react';
import { apiFetch } from '../../api';
import { useConfirmedJob } from '../../hooks/useJob';
import type { QueueData } from '../../types';
import { ConfirmJobModal } from '../ConfirmJobModal';

interface Props {
  notify: (msg: string) => void;
  onQueue: (q: QueueData) => void;
  onJobStarted?: (id: string) => void;
  reload: () => void;
}

const TIME_RE = /^([01]\d|2[0-3]):[0-5]\d$/;

/** Start the night GPU queue (dry run + confirm, optional stop time) and clear finished items. */
export function QueueTools({ notify, onQueue, onJobStarted, reload }: Props) {
  const [bitis, setBitis] = useState('');
  const [hataDurdur, setHataDurdur] = useState(true);
  const job = useConfirmedJob(notify, onJobStarted);
  const timeOk = !bitis || TIME_RE.test(bitis);

  const clean = async () => {
    try {
      onQueue((await apiFetch<{ queue: QueueData }>('/api/queue/clean', { method: 'POST' })).queue);
      notify('Biten isler kuyruktan temizlendi.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kuyruk temizlenemedi');
    }
  };

  return (
    <div className="actions-row" style={{ flexWrap: 'wrap' }}>
      <input className="input-field mono" style={{ width: 90 }} placeholder="bitis SS:DD" value={bitis}
        onChange={(e) => setBitis(e.target.value)} aria-label="Kuyrugun duracagi saat" aria-invalid={!timeOk} />
      <label className="hint"><input type="checkbox" checked={hataDurdur} onChange={(e) => setHataDurdur(e.target.checked)} /> Hatada dur</label>
      <button className="btn btn-sm btn-primary" disabled={!timeOk || job.running}
        onClick={() => job.prepare('/api/queue/start', { bitis: bitis || null, hata_durdur: hataDurdur }, 'Gece kuyrugu')}>
        Kuyrugu baslat
      </button>
      <button className="btn btn-sm" onClick={clean}>Bitenleri temizle</button>
      <ConfirmJobModal pending={job.pending} onCancel={job.cancel} onConfirm={() => job.confirm(reload)} />
    </div>
  );
}

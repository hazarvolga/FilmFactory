import { useState } from 'react';
import { apiFetch } from '../../api';
import type { CueItem, MusicData } from '../../types';
import { Select } from '../ui/Select';
import { useJobSubscriptions } from '../../hooks/useJob';

interface Props {
  slug: string;
  cue: CueItem;
  notify: (msg: string) => void;
  onMusic: (music: MusicData) => void;
  onJobStarted?: (id: string) => void;
}

/** Cue tools that had no button: tempo map, mock-up (maket) and ACE-Step repaint of a time range. */
export function MusicCueTools({ slug, cue, notify, onMusic, onJobStarted }: Props) {
  // Bileşen kapanınca açık iş akışları (SSE) da kapanır.
  const isAbone = useJobSubscriptions();
  const [busy, setBusy] = useState<string | null>(null);
  const [out, setOut] = useState('');
  const [repaint, setRepaint] = useState({ dosya: '', bas: '', son: '', prompt: '' });
  const [confirmRepaint, setConfirmRepaint] = useState(false);
  const base = `/api/projects/${slug}/music/cues/${cue.id}`;
  const files = cue.adaylar.filter((a) => a.exists);

  const quick = async (kind: 'tempo' | 'maket') => {
    setBusy(kind);
    try {
      const res = await apiFetch<{ output: string; music: MusicData }>(`${base}/${kind}`, { method: 'POST' });
      setOut(res.output);
      onMusic(res.music);
      notify(kind === 'tempo' ? `${cue.id}: tempo haritasi yazildi.` : `${cue.id}: maket hazir.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Islem basarisiz');
    } finally {
      setBusy(null);
    }
  };

  const bas = Number(repaint.bas);
  const son = Number(repaint.son);
  const rangeOk = repaint.dosya && repaint.bas !== '' && repaint.son !== '' && bas >= 0 && son > bas;

  const startRepaint = async () => {
    setConfirmRepaint(false);
    try {
      const res = await apiFetch<{ job_id: string }>(`${base}/repaint`, {
        method: 'POST', body: JSON.stringify({ dosya: repaint.dosya, bas, son, prompt: repaint.prompt }),
      });
      onJobStarted?.(res.job_id);
      notify(`${cue.id}: repaint basladi.`);
      isAbone(res.job_id, (ev) => {
        if (ev.line) setOut((p) => `${p}\n${ev.line}`.slice(-3000));
        if (ev.type === 'done') notify(`${cue.id}: repaint bitti.`);
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Repaint baslatilamadi');
    }
  };

  return (
    <section className="panel" aria-label={`${cue.id} araclari`}>
      <div className="panel-title"><span>Cue araclari · {cue.id}</span></div>
      <div className="actions-row">
        <button className="btn btn-sm" disabled={busy !== null} onClick={() => quick('tempo')}>
          {busy === 'tempo' ? 'Hesaplaniyor...' : 'Tempo haritasi'}
        </button>
        <button className="btn btn-sm" disabled={busy !== null} onClick={() => quick('maket')}>
          {busy === 'maket' ? 'Hazirlaniyor...' : 'Maket (click track)'}
        </button>
      </div>
      <details className="niyet-more">
        <summary>Bir araligi yeniden boya (repaint)</summary>
        <Select className="input-field" value={repaint.dosya} aria-label="Repaint adayi"
          onChange={(v) => setRepaint({ ...repaint, dosya: v })}>
          <option value="">Aday secin</option>
          {files.map((a) => <option key={a.rel_path} value={a.rel_path}>{a.name}</option>)}
        </Select>
        <div className="actions-row">
          <input className="input-field" inputMode="decimal" placeholder="bas (sn)" aria-label="Baslangic saniyesi"
            value={repaint.bas} onChange={(e) => setRepaint({ ...repaint, bas: e.target.value })} />
          <input className="input-field" inputMode="decimal" placeholder="son (sn)" aria-label="Bitis saniyesi"
            value={repaint.son} onChange={(e) => setRepaint({ ...repaint, son: e.target.value })} />
        </div>
        <input className="input-field" placeholder="Istem (istege bagli, Ingilizce)" aria-label="Repaint istemi"
          value={repaint.prompt} onChange={(e) => setRepaint({ ...repaint, prompt: e.target.value })} />
        <button className="btn btn-sm" disabled={!rangeOk} onClick={() => setConfirmRepaint(true)}>Repaint</button>
      </details>
      {out && <pre className="log-console">{out.trim()}</pre>}
      {confirmRepaint && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Repaint onayi">
          <div className="modal" style={{ maxWidth: 460 }}>
            <div className="modal-head"><strong>Repaint baslatilsin mi?</strong></div>
            <div className="modal-body">
              <p>{repaint.dosya.split('/').pop()} · {bas}-{son} sn araligi ACE-Step ile yeniden uretilir.</p>
              <p className="hint">GPU kullanir; aralik uzunluguna gore yaklasik 1-3 dk.</p>
            </div>
            <div className="modal-foot">
              <button className="btn btn-ghost" onClick={() => setConfirmRepaint(false)}>Vazgec</button>
              <button className="btn btn-primary" onClick={startRepaint}>Baslat</button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}

import { useState } from 'react';
import { apiFetch, subscribeJobLogs } from '../../api';
import type { MasterData } from '../../types';

// finish.py PRESETS
const PRESETS = ['youtube_4k', 'youtube_4k_21x9', 'youtube_2k_21x9', 'youtube_1080', 'vimeo_master',
  'instagram_reels', 'tiktok', 'x_twitter', 'prores_master', 'archive_h265'];

interface Props {
  slug: string;
  master: MasterData;
  notify: (msg: string) => void;
  onJobStarted?: (id: string) => void;
  onDone: () => void;
}

/** 4K conform/relink and the delivery export, both missing from the old screen. */
export function MasterTools({ slug, master, notify, onJobStarted, onDone }: Props) {
  const [src, setSrc] = useState('');
  const [preset, setPreset] = useState(master.default_preset);
  const [confirm, setConfirm] = useState<'conform' | 'export' | null>(null);
  const [log, setLog] = useState<string[]>([]);
  const outRel = src ? `08_teslim/export/${src.split('/').pop()?.replace(/\.[^.]+$/, '')}_${preset}.mp4` : '';

  const start = async (kind: 'conform' | 'export') => {
    setConfirm(null);
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/master/${kind}`, {
        method: 'POST',
        body: kind === 'export' ? JSON.stringify({ in_rel_path: src, out_rel_path: outRel, preset }) : undefined,
      });
      onJobStarted?.(res.job_id);
      setLog([`${kind === 'conform' ? '4K conform' : 'Export'} basladi...`]);
      subscribeJobLogs(res.job_id, (ev) => {
        if (ev.line) setLog((p) => [...p.slice(-12), ev.line!]);
        if (ev.type === 'done' || ev.type === 'error') {
          notify(ev.type === 'done' ? 'Is tamamlandi.' : 'Is hata verdi.');
          onDone();
        }
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Is baslatilamadi');
    }
  };

  return (
    <section className="panel" style={{ marginBottom: 16 }} aria-label="Conform ve export">
      <div className="panel-title"><span>Conform ve teslim</span></div>
      <div className="actions-row">
        <button className="btn btn-sm" onClick={() => setConfirm('conform')}>4K conform (eksik 4K'leri uret)</button>
      </div>
      <div className="actions-row" style={{ marginTop: 10 }}>
        <select className="input-field" value={src} onChange={(e) => setSrc(e.target.value)} aria-label="Kaynak master">
          <option value="">Kaynak master secin</option>
          {master.masters.map((m) => <option key={m.rel_path} value={m.rel_path}>{m.name}</option>)}
        </select>
        <select className="input-field mono" style={{ width: 170 }} value={preset} onChange={(e) => setPreset(e.target.value)}
          aria-label="Export preset">
          {[...new Set([master.default_preset, ...PRESETS])].map((p) => <option key={p} value={p}>{p}</option>)}
        </select>
        <button className="btn btn-sm" disabled={!src || !preset.trim()} onClick={() => setConfirm('export')}>Export</button>
      </div>
      {outRel && <p className="hint mono">Cikti: {outRel}</p>}
      {log.length > 0 && <div className="log-console">{log.join('\n')}</div>}
      {confirm && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Onay">
          <div className="modal" style={{ maxWidth: 480 }}>
            <div className="modal-head"><strong>{confirm === 'conform' ? '4K conform' : 'Export'} baslatilsin mi?</strong></div>
            <div className="modal-body">
              <p className="hint">
                {confirm === 'conform'
                  ? 'Eksik 4K klipler optik yukseltmeyle uretilir (LOOK=0, 10-bit HEVC). Klip basina birkac dakika; GPU kullanir.'
                  : `${src.split('/').pop()} -> ${outRel} (${preset}).`}
              </p>
            </div>
            <div className="modal-foot">
              <button className="btn btn-ghost" onClick={() => setConfirm(null)}>Vazgec</button>
              <button className="btn btn-primary" onClick={() => start(confirm)}>Baslat</button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}

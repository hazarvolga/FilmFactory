import { useEffect, useState } from 'react';
import { apiFetch } from '../../api';
import type { MasterData } from '../../types';
import { Select } from '../ui/Select';
import { useJobSubscriptions } from '../../hooks/useJob';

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
  // Bileşen kapanınca açık iş akışları (SSE) da kapanır.
  const isAbone = useJobSubscriptions();
  const defaultSrc = master.masters[0]?.rel_path || master.rough_cuts?.[0]?.rel_path || '';
  const [src, setSrc] = useState(defaultSrc);
  const [preset, setPreset] = useState(master.default_preset);
  const [confirm, setConfirm] = useState<'conform' | 'export' | null>(null);
  const [log, setLog] = useState<string[]>([]);

  useEffect(() => {
    setSrc((prev) => prev || master.masters[0]?.rel_path || master.rough_cuts?.[0]?.rel_path || '');
  }, [master.masters, master.rough_cuts]);

  const outRel = src ? `08_teslim/export/${src.split('/').pop()?.replace(/\.[^.]+$/, '')}_${preset}.mp4` : '';

  const start = async (kind: 'conform' | 'export') => {
    setConfirm(null);
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/master/${kind}`, {
        method: 'POST',
        body: kind === 'export' ? JSON.stringify({ in_rel_path: src, out_rel_path: outRel, preset }) : undefined,
      });
      onJobStarted?.(res.job_id);
      setLog([`${kind === 'conform' ? '4K conform' : 'Export'} başladı...`]);
      isAbone(res.job_id, (ev) => {
        if (ev.line) setLog((p) => [...p.slice(-12), ev.line!]);
        if (ev.type === 'done' || ev.type === 'error') {
          notify(ev.type === 'done' ? 'İş tamamlandı.' : 'İş hata verdi.');
          onDone();
        }
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'İş başlatılamadı');
    }
  };

  return (
    <section className="panel" style={{ marginBottom: 16 }} aria-label="Conform ve export">
      <div className="panel-title"><span>Conform ve teslim</span></div>
      <div className="actions-row">
        <button className="btn btn-sm" onClick={() => setConfirm('conform')}>4K conform (eksik 4K&apos;leri üret)</button>
      </div>
      <div className="actions-row" style={{ marginTop: 10 }}>
        <Select className="input-field" value={src} onChange={(v) => setSrc(v)} aria-label="Kaynak master">
          <option value="">Kaynak master seçin</option>
          {master.masters.map((m) => <option key={m.rel_path} value={m.rel_path}>{m.name}</option>)}
          {(master.rough_cuts || []).map((r) => (
            <option key={r.rel_path} value={r.rel_path}>Kaba Kurgu · {r.name}</option>
          ))}
        </Select>
        <Select className="input-field mono" style={{ width: 170 }} value={preset} onChange={(v) => setPreset(v)}
          aria-label="Export preset">
          {[...new Set([master.default_preset, ...PRESETS])].map((p) => <option key={p} value={p}>{p}</option>)}
        </Select>
        <button className="btn btn-sm" disabled={!src || !preset.trim()} onClick={() => setConfirm('export')}>Export</button>
      </div>
      {outRel && <p className="hint mono">Çıktı: {outRel}</p>}
      {log.length > 0 && <div className="log-console">{log.join('\n')}</div>}
      {confirm && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Onay">
          <div className="modal" style={{ maxWidth: 480 }}>
            <div className="modal-head"><strong>{confirm === 'conform' ? '4K conform' : 'Export'} başlatılsın mı?</strong></div>
            <div className="modal-body">
              <p className="hint">
                {confirm === 'conform'
                  ? 'Eksik 4K klipler optik yükseltmeyle üretilir (LOOK=0, 10-bit HEVC). Klip başına birkaç dakika; GPU kullanır.'
                  : `${src.split('/').pop()} -> ${outRel} (${preset}).`}
              </p>
            </div>
            <div className="modal-foot">
              <button className="btn btn-ghost" onClick={() => setConfirm(null)}>Vazgeç</button>
              <button className="btn btn-primary" onClick={() => start(confirm)}>Başlat</button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}

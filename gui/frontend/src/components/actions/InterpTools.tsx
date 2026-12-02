import { useEffect, useState } from 'react';
import { apiFetch } from '../../api';
import type { MasterData } from '../../types';
import { Select } from '../ui/Select';
import { useJobSubscriptions } from '../../hooks/useJob';

interface Props {
  slug: string;
  master: MasterData;
  notify: (msg: string) => void;
  onJobStarted?: (id: string) => void;
  onDone: () => void;
}

const FPS_OPTIONS = [48, 60, 30, 24];
const ENGINES: { value: string; label: string }[] = [
  { value: 'auto', label: 'Otomatik (RIFE kuruluysa RIFE)' },
  { value: 'rife', label: 'AI · RIFE v4.6' },
  { value: 'ffmpeg', label: 'FFmpeg (hızlı harekette bulanabilir)' },
];
const LOG_LINES = 8;

/** Frame interpolation: raises a clip to a higher frame rate (sinema.py bitir interp), clean 10-bit HEVC output. */
export function InterpTools({ slug, master, notify, onJobStarted, onDone }: Props) {
  // Bileşen kapanınca açık iş akışları (SSE) da kapanır.
  const isAbone = useJobSubscriptions();
  const sources = [
    ...master.masters.map((m) => ({ rel: m.rel_path, label: m.name })),
    ...(master.clips_4k || []).map((c) => ({ rel: c.rel_path, label: `4K · ${c.name}` })),
    ...(master.rough_cuts || []).map((r) => ({ rel: r.rel_path, label: `Kaba Kurgu · ${r.name}` })),
  ];
  const [src, setSrc] = useState('');
  const [fps, setFps] = useState(FPS_OPTIONS[0]);
  const [engine, setEngine] = useState(ENGINES[0].value);
  const [busy, setBusy] = useState(false);
  const [log, setLog] = useState<string[]>([]);

  const firstSource = sources[0]?.rel || '';
  useEffect(() => {
    setSrc((prev) => prev || firstSource);
  }, [firstSource]);

  const handleStart = async () => {
    if (!src) return;
    setBusy(true);
    try {
      const res = await apiFetch<{ job_id: string; out_rel_path: string }>(`/api/projects/${slug}/master/interp`, {
        method: 'POST',
        body: JSON.stringify({ in_rel_path: src, fps, engine, codec: 'hevc10' }),
      });
      onJobStarted?.(res.job_id);
      setLog([`Akıcılaştırma başladı: ${res.out_rel_path}`]);
      isAbone(res.job_id, (ev) => {
        if (ev.line) setLog((prev) => [...prev.slice(-LOG_LINES), ev.line!]);
        if (ev.type === 'done' || ev.type === 'error') {
          setBusy(false);
          notify(ev.type === 'done' ? `${fps} fps sürüm hazır: ${res.out_rel_path}` : 'Akıcılaştırma hata verdi.');
          onDone();
        }
      });
    } catch (err: unknown) {
      setBusy(false);
      notify(err instanceof Error ? err.message : 'Akıcılaştırma başlatılamadı');
    }
  };

  return (
    <section className="panel" style={{ marginBottom: 16 }} aria-label="Akıcılaştırma">
      <div className="panel-title"><span>Akıcılaştırma (ara kare)</span></div>
      <div className="actions-row">
        <Select className="input-field" value={src} onChange={(v) => setSrc(v)} aria-label="Akıcılaştırılacak video" disabled={busy}>
          {sources.length === 0 && <option value="">Kaynak video bulunamadı</option>}
          {sources.map((s) => <option key={s.rel} value={s.rel}>{s.label}</option>)}
        </Select>
        <Select className="input-field mono" style={{ width: 110 }} value={String(fps)} onChange={(v) => setFps(Number(v))}
          aria-label="Hedef kare hızı" disabled={busy}>
          {FPS_OPTIONS.map((f) => <option key={f} value={f}>{f} fps</option>)}
        </Select>
        <Select className="input-field" style={{ width: 260 }} value={engine} onChange={(v) => setEngine(v)}
          aria-label="Akıcılaştırma motoru" disabled={busy}>
          {ENGINES.map((en) => <option key={en.value} value={en.value}>{en.label}</option>)}
        </Select>
        <button className="btn btn-sm btn-primary" onClick={handleStart} disabled={busy || !src}>
          {busy ? 'Çalışıyor…' : 'Akıcılaştır'}
        </button>
      </div>
      <p className="hint" style={{ marginTop: 8 }}>
        Kaynağın yanına <span className="mono">_{fps}fps</span> ekiyle yeni bir dosya yazılır (10-bit HEVC, Rec.709, LOOK=0); kaynak
        değişmez. Hedef kare hızı kaynaktan yüksek olmalıdır.
      </p>
      {log.length > 0 && <div className="log-console">{log.join('\n')}</div>}
    </section>
  );
}

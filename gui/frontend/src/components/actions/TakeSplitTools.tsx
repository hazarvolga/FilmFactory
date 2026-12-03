import { useCallback, useEffect, useState } from 'react';
import { apiFetch, mediaUrl } from '../../api';
import type { DailiesData } from '../../types';
import { Select } from '../ui/Select';

interface Segment {
  sira: number;
  bas: number;
  son: number;
  sure: number;
  dosya: string;
  rel_path: string;
}

interface Batch {
  parti: string;
  source: string;
  toplam: number;
  parcalar: Segment[];
}

interface ShotOption {
  shot_id: string;
  purpose: string;
}

interface Props {
  slug: string;
  shots: ShotOption[];
  notify: (msg: string) => void;
  onDailies: (d: DailiesData) => void;
}

const SOURCES: { value: string; label: string }[] = [
  { value: 'higgsfield', label: 'Higgsfield' },
  { value: 'flow', label: 'Google Flow' },
  { value: 'kling', label: 'Kling' },
  { value: 'harici', label: 'Harici .mp4' },
];

const segmentKey = (parti: string, dosya: string) => `${parti}/${dosya}`;

/** Cuts a long external clip at its scene cuts; the director assigns each segment to a shot (never automatic). */
export function TakeSplitTools({ slug, shots, notify, onDailies }: Props) {
  const [batches, setBatches] = useState<Batch[]>([]);
  const [source, setSource] = useState(SOURCES[0].value);
  const [busy, setBusy] = useState(false);
  // segment key -> chosen shot id ('' = leave waiting)
  const [choice, setChoice] = useState<Record<string, string>>({});
  // One <video> at a time, same reason as the takes grid.
  const [playing, setPlaying] = useState<string | null>(null);

  const base = `/api/projects/${encodeURIComponent(slug)}/dailies`;

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<{ partiler: Batch[] }>(`${base}/split-batches`);
      setBatches(res.partiler ?? []);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Bekleyen parçalar okunamadı');
    }
  }, [base, notify]);

  useEffect(() => {
    setChoice({});
    setPlaying(null);
    load();
  }, [load]);

  const handleSplit = async (file: File) => {
    setBusy(true);
    try {
      const res = await fetch(`${base}/split-take?source=${encodeURIComponent(source)}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/octet-stream' },
        body: file,
      });
      const payload = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(payload.detail || `Klip bölünemedi (${res.status})`);
      setBatches(payload.partiler as Batch[]);
      const count = (payload.parti as Batch).parcalar.length;
      notify(count > 1 ? `Klip ${count} parçaya bölündü. Parçaları planlara atayın.` : 'Klipte kesim bulunamadı; tek parça olarak bekliyor.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Klip bölünemedi');
    } finally {
      setBusy(false);
    }
  };

  const handleAssign = async (batch: Batch) => {
    const atamalar = batch.parcalar
      .map((p) => ({ dosya: p.dosya, shot_id: choice[segmentKey(batch.parti, p.dosya)] || '' }))
      .filter((a) => a.shot_id);
    if (atamalar.length === 0) return;
    setBusy(true);
    try {
      const res = await apiFetch<{ eklenen: string[]; partiler: Batch[]; dailies: DailiesData }>(
        `${base}/split-batches/${batch.parti}/assign`,
        { method: 'POST', body: JSON.stringify({ atamalar }) },
      );
      setBatches(res.partiler ?? []);
      setPlaying(null);
      onDailies(res.dailies);
      notify(`${res.eklenen.length} parça YEDEK take olarak eklendi. Seçimi aşağıdan yapın.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Parçalar plana eklenemedi');
    } finally {
      setBusy(false);
    }
  };

  const handleDiscard = async (batch: Batch) => {
    if (!window.confirm(`Bekleyen ${batch.parcalar.length} parça ve yüklenen kopya Çöp Sepeti'ne taşınsın mı?`)) return;
    setBusy(true);
    try {
      const res = await apiFetch<{ partiler: Batch[] }>(`${base}/split-batches/${batch.parti}`, { method: 'DELETE' });
      setBatches(res.partiler ?? []);
      setPlaying(null);
      notify("Bekleyen parçalar Çöp Sepeti'ne taşındı.");
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Parçalar kaldırılamadı');
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel" aria-label="Uzun klibi sahnelere böl">
      <div className="panel-title">
        <span>Uzun klibi sahnelere böl</span>
        <span className="actions-row" style={{ gap: 6 }}>
          <Select className="input-field" style={{ width: 'auto', padding: '4px 8px', fontSize: 12 }} value={source}
            onChange={(v) => setSource(v)} aria-label="Bölünecek klibin kaynağı" disabled={busy}>
            {SOURCES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
          </Select>
          <label className="btn btn-sm" style={{ cursor: busy ? 'not-allowed' : 'pointer' }}
            title="Birden çok plan içeren klibi kesim noktalarından parçalara ayırır">
            {busy ? 'Çalışıyor…' : 'Klip seç ve böl (.mp4)'}
            <input type="file" accept=".mp4,.mov,video/mp4" disabled={busy} style={{ display: 'none' }}
              onChange={(e) => {
                const f = e.target.files?.[0];
                e.target.value = '';
                if (f) void handleSplit(f);
              }} />
          </label>
        </span>
      </div>
      <p className="hint">
        Klip kesim noktalarından otomatik bölünür; hangi parçanın hangi plana gideceğini siz seçersiniz. Atanan parça o planın
        YEDEK take&apos;i olur, atanmayan parça burada bekler.
      </p>

      {batches.map((batch) => {
        const chosen = batch.parcalar.filter((p) => choice[segmentKey(batch.parti, p.dosya)]).length;
        return (
          <div key={batch.parti} style={{ marginTop: 14 }}>
            <div className="panel-title" style={{ marginBottom: 8 }}>
              <span className="mono" style={{ fontSize: 12 }}>
                {batch.source} · {batch.parti} · bekleyen {batch.parcalar.length} / {batch.toplam} parça
              </span>
              <span className="actions-row" style={{ gap: 6 }}>
                <button className="btn btn-sm btn-primary" disabled={busy || chosen === 0} onClick={() => handleAssign(batch)}>
                  Seçilenleri plana ekle ({chosen})
                </button>
                <button className="btn btn-sm btn-danger" disabled={busy} onClick={() => handleDiscard(batch)}>Kalanı kaldır</button>
              </span>
            </div>
            <div className="storyboard-grid">
              {batch.parcalar.map((p) => {
                const key = segmentKey(batch.parti, p.dosya);
                return (
                  <div key={key} className="shot-card">
                    <div className="shot-frame-wrap dailies-frame ratio-16x9">
                      {playing === key ? (
                        <video controls autoPlay preload="auto" src={mediaUrl(slug, p.rel_path)} />
                      ) : (
                        <button className="play-btn" aria-label={`Parça ${p.sira} oynat`} onClick={() => setPlaying(key)}>▶ Oynat</button>
                      )}
                    </div>
                    <div className="shot-body">
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <strong className="mono" style={{ fontSize: 11 }}>Parça {p.sira}</strong>
                        <span className="metric-pill">{p.bas.toFixed(1)} – {p.son.toFixed(1)} sn · <strong>{p.sure.toFixed(1)} sn</strong></span>
                      </div>
                      <Select className="input-field" style={{ marginTop: 8, fontSize: 12 }} value={choice[key] || ''}
                        onChange={(v) => setChoice((prev) => ({ ...prev, [key]: v }))}
                        aria-label={`Parça ${p.sira} için plan`} disabled={busy}>
                        <option value="">Plan seçin (atama yok)</option>
                        {shots.map((s) => <option key={s.shot_id} value={s.shot_id}>{s.shot_id} · {s.purpose}</option>)}
                      </Select>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        );
      })}
    </section>
  );
}

import { useCallback, useEffect, useState } from 'react';
import { apiFetch, mediaUrl, subscribeJobLogs } from '../api';

interface Props {
  slug: string;
  notify: (msg: string) => void;
  onJobStarted?: (jobId: string) => void;
}

interface EditOverview {
  edit_json: {
    fps?: number;
    baslik?: string;
    cozunurluk?: number[];
    klipler?: { shot?: string; take?: string; giris?: number; cikis?: number }[];
    ses?: { dosya?: string; at?: number; rol?: string; gain_db?: number }[];
  };
  hareket_ready: boolean;
  anlar_ready: boolean;
  exports: { name: string; rel_path: string; ext: string }[];
}

export function KurguView({ slug, notify, onJobStarted }: Props) {
  const [data, setData] = useState<EditOverview | null>(null);
  const [stil, setStil] = useState('menke');

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<EditOverview>(`/api/projects/${slug}/edit`);
      setData(res);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kurgu verisi yuklenemedi');
    }
  }, [slug, notify]);

  useEffect(() => {
    load();
  }, [load]);

  const handleRoughCut = async () => {
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/edit/rough`, {
        method: 'POST',
        body: JSON.stringify({ render_yok: false }),
      });
      onJobStarted?.(res.job_id);
      notify('Kaba kurgu, EDL (CMX3600) ve FCPXML 1.8 uretiliyor...');
      subscribeJobLogs(res.job_id, (ev) => {
        if (ev.type === 'done') load();
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kaba kurgu baslatilamadi');
    }
  };

  const handleKinetic = async (mode: 'hareket' | 'anlar' | 'fragman' | 'ritim') => {
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/edit/kinetic`, {
        method: 'POST',
        body: JSON.stringify({ mode, stil }),
      });
      onJobStarted?.(res.job_id);
      notify(`Kinetik kurgu (${mode}) baslatildi...`);
      subscribeJobLogs(res.job_id, (ev) => {
        if (ev.type === 'done') load();
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kinetik kurgu baslatilamadi');
    }
  };

  const handleReveal = async (relPath: string) => {
    await apiFetch('/api/system/reveal', {
      method: 'POST',
      body: JSON.stringify({ slug, rel_path: relPath }),
    });
  };

  const mp4s = (data?.exports || []).filter((e) => e.ext === 'mp4');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="view-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="view-title">Kurgu ve Kinetik Fragman Masasi</h1>
          <p className="view-subtitle">
            edit.json zaman cizelgesi, DaVinci Resolve EDL/FCPXML ciktilari ve muzige oturan kinetik an kurgusu.
          </p>
        </div>
        <div className="actions-row">
          <select className="input-field" style={{ width: 'auto' }} value={stil} onChange={(e) => setStil(e.target.value)}>
            {['menke', 'murch', 'schoonmaker', 'walker', 'eisenstein'].map((st) => (
              <option key={st} value={st}>Stil: {st}</option>
            ))}
          </select>
          <button className="btn" onClick={() => handleKinetic('hareket')}>Hareket Analizi</button>
          <button className="btn" onClick={() => handleKinetic('anlar')}>An Havuzu</button>
          <button className="btn" onClick={() => handleKinetic('fragman')}>Kinetik Fragman</button>
          <button className="btn btn-primary" onClick={handleRoughCut}>Kaba Kurgu + EDL/FCPXML</button>
        </div>
      </div>

      {mp4s[0] && (
        <div className="panel">
          <div className="panel-title">
            <span>Onizleme: {mp4s[0].name}</span>
            <button className="btn btn-sm" onClick={() => handleReveal(mp4s[0].rel_path)}>Finder&apos;da Ac</button>
          </div>
          <video controls preload="metadata" style={{ width: '100%', maxHeight: 340, background: '#000', borderRadius: 10 }} src={mediaUrl(slug, mp4s[0].rel_path)} />
        </div>
      )}

      <div className="panel">
        <div className="panel-title">
          <span>Zaman Cizelgesi ve Resolve Ciktilari ({data?.exports.length || 0} dosya)</span>
        </div>
        <div className="queue-list">
          {(data?.exports || []).map((ex) => (
            <div key={ex.rel_path} className="queue-row" style={{ gridTemplateColumns: '64px 1fr 90px' }}>
              <span className="gate-chip gate-next">{ex.ext}</span>
              <span className="mono">{ex.rel_path}</span>
              <button className="btn btn-sm" onClick={() => handleReveal(ex.rel_path)}>Finder</button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

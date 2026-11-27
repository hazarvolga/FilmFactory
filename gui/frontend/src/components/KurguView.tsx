import { useCallback, useEffect, useRef, useState } from 'react';
import { apiFetch, mediaUrl, subscribeJobLogs } from '../api';
import type { EditOverview } from '../types';

interface Props {
  slug: string;
  notify: (msg: string) => void;
  onJobStarted?: (jobId: string) => void;
}

export function KurguView({ slug, notify, onJobStarted }: Props) {
  const [preview, setPreview] = useState('');
  const [data, setData] = useState<EditOverview | null>(null);
  const [stil, setStil] = useState('menke');
  const [katmanBindir, setKatmanBindir] = useState(false);
  const [muteClipAudio, setMuteClipAudio] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const overlayInitialized = useRef(false);

  useEffect(() => {
    overlayInitialized.current = false;
    setKatmanBindir(false);
    setMuteClipAudio(true);
  }, [slug]);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<EditOverview>(`/api/projects/${slug}/edit`);
      setData(res);
      if (!overlayInitialized.current) {
        overlayInitialized.current = true;
        setKatmanBindir((res.overlay_shots?.length ?? 0) > 0);
        const hasAudio = (res.edit_json?.ses?.length ?? 0) > 0;
        const explicitMute = res.edit_json?.klip_sesi_db === null;
        setMuteClipAudio(explicitMute || hasAudio);
      }
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kurgu verisi yüklenemedi');
    }
  }, [slug, notify]);

  useEffect(() => {
    load();
  }, [load]);

  const handleRoughCut = async () => {
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/edit/rough`, {
        method: 'POST',
        body: JSON.stringify({
          render_yok: false,
          katman_bindir: katmanBindir,
          mute_clip_audio: muteClipAudio,
        }),
      });
      onJobStarted?.(res.job_id);
      notify(
        katmanBindir
          ? 'Kaba kurgu (Motion Graphic / Tipografi katmanlarıyla), EDL ve FCPXML 1.8 üretiliyor...'
          : 'Kaba kurgu, EDL (CMX3600) ve FCPXML 1.8 üretiliyor...',
      );
      subscribeJobLogs(res.job_id, (ev) => {
        if (ev.type === 'done') load();
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kaba kurgu başlatılamadı');
    }
  };

  const handleKinetic = async (mode: 'hareket' | 'anlar' | 'fragman' | 'ritim') => {
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/edit/kinetic`, {
        method: 'POST',
        body: JSON.stringify({ mode, stil }),
      });
      onJobStarted?.(res.job_id);
      notify(`Kinetik kurgu (${mode}) başlatıldı...`);
      subscribeJobLogs(res.job_id, (ev) => {
        if (ev.type === 'done') load();
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kinetik kurgu başlatılamadı');
    }
  };

  const handleSyncSelected = async () => {
    setSyncing(true);
    try {
      const res = await apiFetch<{ synced: boolean; clip_count: number; edit: EditOverview }>(
        `/api/projects/${slug}/edit/sync-selected`,
        { method: 'POST' },
      );
      setData(res.edit);
      notify(
        res.synced
          ? `edit.json güncellendi: ${res.clip_count} seçili take eklendi.`
          : 'Dailies içinde SECILDI işaretli take bulunamadı.',
      );
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Seçili take\'ler aktarılamadı');
    } finally {
      setSyncing(false);
    }
  };

  const handleReveal = async (relPath: string) => {
    await apiFetch('/api/system/reveal', {
      method: 'POST',
      body: JSON.stringify({ slug, rel_path: relPath }),
    });
  };

  const mp4s = (data?.exports || []).filter((e) => e.ext === 'mp4');
  const overlayShots = data?.overlay_shots || [];
  // Newest cut first (the backend sorts by modification time); the director can pick any other mp4 with "Oynat".
  const current = mp4s.find((m) => m.rel_path === preview) || mp4s[0];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="view-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="view-title">Kurgu ve Kinetik Fragman Masası</h1>
          <p className="view-subtitle">
            edit.json zaman çizelgesi, DaVinci Resolve EDL/FCPXML çıktıları ve müziğe oturan kinetik an kurgusu.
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
          <button className="btn" disabled={syncing} onClick={handleSyncSelected}>
            {syncing ? 'Aktarılıyor...' : "Seçili take'lerden doldur"}
          </button>
          <button className="btn btn-primary" onClick={handleRoughCut}>Kaba Kurgu + EDL/FCPXML</button>
        </div>
      </div>

      <div className="panel" style={{ padding: '10px 14px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 14, flexWrap: 'wrap' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 18, flexWrap: 'wrap' }}>
          <label className="cleanup-check" style={{ margin: 0 }}>
            <input
              type="checkbox"
              checked={katmanBindir}
              onChange={(e) => setKatmanBindir(e.target.checked)}
            />
            <span>Motion Graphic / Tipografi katmanlarını bindir</span>
            {overlayShots.length > 0 ? (
              <span className="cast-chip st-locked" title={overlayShots.join(', ')}>
                ({overlayShots.length} plan hazır)
              </span>
            ) : (
              <span className="hint">(henüz hazır katman yok)</span>
            )}
          </label>
          <label className="cleanup-check" style={{ margin: 0 }}>
            <input
              type="checkbox"
              checked={muteClipAudio}
              onChange={(e) => setMuteClipAudio(e.target.checked)}
            />
            <span>AI klip sesini sustur</span>
          </label>
        </div>
        <div className="actions-row" style={{ gap: 8 }}>
          {(data?.edit_json?.ses || []).length > 0 && (
            <span className="cast-chip st-locked mono" title={(data?.edit_json?.ses || []).map((s) => s.dosya).join(', ')}>
              Ses: {data?.edit_json?.ses?.[0]?.dosya?.split('/').pop()}
            </span>
          )}
          <span className="hint mono" style={{ fontSize: 11 }}>
            03_previz/kod/overlays/
          </span>
        </div>
      </div>

      {current && (
        <div className="panel">
          <div className="panel-title">
            <span>Önizleme: {current.name}</span>
            <button className="btn btn-sm" onClick={() => handleReveal(current.rel_path)}>Finder&apos;da Aç</button>
          </div>
          <video key={current.rel_path} controls preload="metadata" style={{ width: '100%', maxHeight: 340, background: '#000', borderRadius: 10 }} src={mediaUrl(slug, current.rel_path)} />
        </div>
      )}

      <div className="panel">
        <div className="panel-title">
          <span>Zaman Çizelgesi ve Resolve Çıktıları ({data?.exports.length || 0} dosya)</span>
        </div>
        <div className="queue-list">
          {(data?.exports || []).map((ex) => (
            <div key={ex.rel_path} className="queue-row" style={{ gridTemplateColumns: '64px 1fr 150px' }}>
              <span className="gate-chip gate-next">{ex.ext}</span>
              <span className="mono">{ex.rel_path}</span>
              <span className="actions-row" style={{ gap: 5 }}>
                {ex.ext === 'mp4' && (
                  <button className={`btn btn-sm ${current?.rel_path === ex.rel_path ? 'btn-primary' : ''}`} onClick={() => setPreview(ex.rel_path)}>
                    {current?.rel_path === ex.rel_path ? 'Açık' : 'Oynat'}
                  </button>
                )}
                <button className="btn btn-sm" onClick={() => handleReveal(ex.rel_path)}>Finder</button>
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

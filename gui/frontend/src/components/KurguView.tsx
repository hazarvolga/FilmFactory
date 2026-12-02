import { useCallback, useEffect, useRef, useState } from 'react';
import { apiFetch, mediaUrl } from '../api';
import { useJobSubscription } from '../hooks/useJob';
import { miksUyari } from '../lib/miksUyari';
import type { EditAudioLayer, EditClip, EditOverview } from '../types';
import { EditTimeline } from './EditTimeline';
import { PickupPanel } from './PickupPanel';
import { Select } from './ui/Select';
import { YuklemeSeridi } from './YuklemeSeridi';
import { ViewTitle } from './ViewTitle';

interface Props {
  slug: string;
  refreshTick?: number;
  notify: (msg: string) => void;
  onJobStarted?: (jobId: string) => void;
}

export function KurguView({ slug, refreshTick = 0, notify, onJobStarted }: Props) {
  const { subscribe: subscribeJob } = useJobSubscription();
  const [preview, setPreview] = useState('');
  const [data, setData] = useState<EditOverview | null>(null);
  const [yukHata, setYukHata] = useState<string | null>(null);
  const [stil, setStil] = useState('menke');
  const [katmanBindir, setKatmanBindir] = useState(false);
  const [muteClipAudio, setMuteClipAudio] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [savingTimeline, setSavingTimeline] = useState(false);
  const [playhead, setPlayhead] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const overlayInitialized = useRef(false);
  const videoRef = useRef<HTMLVideoElement | null>(null);

  useEffect(() => {
    overlayInitialized.current = false;
    setKatmanBindir(false);
    setMuteClipAudio(true);
    setPlayhead(0);
    setIsPlaying(false);
  }, [slug]);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<EditOverview>(`/api/projects/${slug}/edit`);
      setData(res);
      setYukHata(null);
      if (!overlayInitialized.current) {
        overlayInitialized.current = true;
        setKatmanBindir((res.overlay_shots?.length ?? 0) > 0);
        const hasAudio = (res.edit_json?.ses?.length ?? 0) > 0;
        const explicitMute = res.edit_json?.klip_sesi_db === null;
        setMuteClipAudio(explicitMute || hasAudio);
        if (res.oneriler?.stil) {
          setStil(res.oneriler.stil);
        }
      }
    } catch (err: unknown) {
      const ileti = err instanceof Error ? err.message : 'Kurgu verisi yüklenemedi';
      setYukHata(ileti);
      notify(ileti);
    }
  }, [slug, notify]);

  useEffect(() => {
    load();
  }, [load, refreshTick]);

  const handleSaveTimeline = async (klipler: EditClip[], ses: EditAudioLayer[], renderAfter: boolean) => {
    setSavingTimeline(true);
    try {
      const res = await apiFetch<{ ok: boolean; edit: EditOverview }>(`/api/projects/${slug}/edit`, {
        method: 'PUT',
        body: JSON.stringify({
          klipler,
          ses,
          update_klip_sesi_db: true,
          klip_sesi_db: muteClipAudio ? null : 0.0,
        }),
      });
      setData(res.edit);
      notify(renderAfter ? 'Zaman çizelgesi kaydedildi, kaba kurgu güncelleniyor...' : 'Zaman çizelgesi edit.json dosyasına kaydedildi.');
      if (renderAfter) {
        await handleRoughCut();
      }
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Zaman çizelgesi kaydedilemedi');
    } finally {
      setSavingTimeline(false);
    }
  };

  const handleSeek = (sec: number) => {
    setPlayhead(sec);
    if (videoRef.current && Number.isFinite(sec)) {
      videoRef.current.currentTime = sec;
    }
  };

  const handleTogglePlay = useCallback(() => {
    const v = videoRef.current;
    if (!v) return;
    if (v.paused) {
      void v.play().catch(() => {});
    } else {
      v.pause();
    }
  }, []);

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
      subscribeJob(res.job_id, (ev) => {
        if (ev.type === 'done') {
          load();
        } else if (ev.type === 'error') {
          notify(ev.line || 'Kaba kurgu üretimi hata ile sonlandı.');
        }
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
      subscribeJob(res.job_id, (ev) => {
        if (ev.type === 'done') {
          load();
        } else if (ev.type === 'error') {
          notify(ev.line || `Kinetik kurgu (${mode}) hata ile sonlandı.`);
        }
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
    try {
      await apiFetch('/api/system/reveal', {
        method: 'POST',
        body: JSON.stringify({ slug, rel_path: relPath }),
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Finder açılamadı');
    }
  };

  const mp4s = (data?.exports || []).filter((e) => e.ext === 'mp4');
  const overlayShots = data?.overlay_shots || [];
  // Newest cut first (the backend sorts by modification time); the director can pick any other mp4 with "Oynat".
  const current = mp4s.find((m) => m.rel_path === preview) || mp4s[0];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <YuklemeSeridi yukleniyor={!data && !yukHata} hata={yukHata} onTekrar={() => { void load(); }} />
      <div className="view-header" style={{ marginBottom: 0 }}>
        <div>
          <ViewTitle className="view-title">Kurgu ve Kinetik Fragman Masası</ViewTitle>
          <p className="view-subtitle">
            edit.json zaman çizelgesi, DaVinci Resolve EDL/FCPXML çıktıları ve müziğe oturan kinetik an kurgusu.
          </p>
        </div>
        <div className="actions-row">
          <Select
            className="input-field"
            style={{ width: 'auto', maxWidth: 260 }}
            value={stil}
            onChange={(v) => setStil(v)}
            title={data?.oneriler?.stil_nedeni || 'Kurgu / yönetmen ritim stili'}
          >
            {(data?.oneriler?.stil_secenekleri || [
              { id: 'menke', ad: 'Sally Menke' },
              { id: 'murch', ad: 'Walter Murch' },
              { id: 'schoonmaker', ad: 'Thelma Schoonmaker' },
              { id: 'walker', ad: 'Joe Walker' },
              { id: 'eisenstein', ad: 'Eisenstein' },
            ]).map((st) => (
              <option key={st.id} value={st.id}>
                {st.id === data?.oneriler?.stil ? `★ ${st.ad} (Önerilen)` : st.ad}
              </option>
            ))}
          </Select>
          <button className="btn" onClick={() => handleKinetic('hareket')}>Hareket Analizi</button>
          <button className="btn" onClick={() => handleKinetic('anlar')}>An Havuzu</button>
          <button className="btn" onClick={() => handleKinetic('fragman')}>Kinetik Fragman</button>
          <button className="btn" disabled={syncing} onClick={handleSyncSelected}>
            {syncing ? 'Aktarılıyor...' : "Seçili take'lerden doldur"}
          </button>
          <button className="btn btn-primary" onClick={handleRoughCut}>Kaba Kurgu + EDL/FCPXML</button>
        </div>
      </div>

      <PickupPanel slug={slug} refreshTick={refreshTick} notify={notify} />

      {data?.oneriler && (
        <div className="panel nle-rec-bar">
          <div className="nle-rec-item">
            <span className="nle-rec-label">Brief Kurgu Önerisi</span>
            <strong>{data.oneriler.stil}</strong>
            <span className="hint">{data.oneriler.stil_nedeni}</span>
          </div>
          <div className="nle-rec-item">
            <span className="nle-rec-label">Geçiş Stratejisi</span>
            <span>{data.oneriler.gecis_onerisi}</span>
          </div>
          <div className="nle-rec-item">
            <span className="nle-rec-label">Renk / Grade Kilidi</span>
            <span className="hint" title={data.oneriler.renk_notu}>{data.oneriler.renk_notu}</span>
          </div>
        </div>
      )}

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
            {miksUyari(current) && <span className="warn" role="alert">{miksUyari(current)}</span>}
            <button className="btn btn-sm" onClick={() => handleReveal(current.rel_path)}>Finder&apos;da Aç</button>
          </div>
          <video
            ref={videoRef}
            key={current.rel_path}
            controls
            preload="metadata"
            onTimeUpdate={(e) => setPlayhead(e.currentTarget.currentTime)}
            onPlay={() => setIsPlaying(true)}
            onPause={() => setIsPlaying(false)}
            onEnded={() => setIsPlaying(false)}
            data-yuvarlak-yok
            style={{ width: '100%', maxHeight: 340, background: '#000', borderRadius: 10 }}
            src={mediaUrl(slug, current.rel_path)}
          />
        </div>
      )}

      <EditTimeline
        slug={slug}
        fps={data?.edit_json?.fps || 24}
        klipler={data?.edit_json?.klipler || []}
        clipMeta={data?.clip_meta || []}
        ses={data?.edit_json?.ses || []}
        overlayShots={overlayShots}
        currentTime={playhead}
        isPlaying={isPlaying}
        saving={savingTimeline}
        onSeek={handleSeek}
        onTogglePlay={handleTogglePlay}
        onSave={handleSaveTimeline}
      />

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

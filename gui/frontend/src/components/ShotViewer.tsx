import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { apiFetch, isBusyConflictError, mediaUrl } from '../api';
import { useJobSubscription } from '../hooks/useJob';
import type { DailiesData, IntentShot, ShotItem } from '../types';
import { useLightbox } from './Lightbox';

interface Props {
  slug: string;
  shots: ShotItem[];
  selectedId: string | null;
  selectedIntent?: IntentShot | null;
  ratioClass?: string;
  refreshTick?: number;
  animatic: { name: string; rel_path: string } | null;
  /** The shot order changed after this animatic was built: its timing no longer matches the cards. */
  stale?: boolean;
  onClearSelection: () => void;
  onReveal: (rel: string) => void;
  onRegionalEdit?: (shot: ShotItem, targetRelPath: string) => void;
  notify?: (msg: string) => void;
  onJobStarted?: (jobId: string) => void;
}

/** Tolerance for treating an animatic as one segment per shot in shotlist order (skill `storyboard animatic`). */
const ALIGN_TOLERANCE = 0.03;
const DEFAULT_SHOT_S = 3;

/** Main viewer: the animatic, jumping to the clicked shot when the animatic is shot-aligned;
 *  otherwise the clicked shot itself (latest/selected take, else keyframe) with quick draft video preview. */
export function ShotViewer({
  slug,
  shots,
  selectedId,
  selectedIntent = null,
  ratioClass = 'ratio-21x9',
  refreshTick = 0,
  animatic,
  stale = false,
  onClearSelection,
  onReveal,
  onRegionalEdit,
  notify,
  onJobStarted,
}: Props) {
  const video = useRef<HTMLVideoElement | null>(null);
  const [duration, setDuration] = useState<number | null>(null);
  const [takes, setTakes] = useState<Record<string, string>>({});
  const [justGenerated, setJustGenerated] = useState(false);
  const [previewRunning, setPreviewRunning] = useState(false);
  const [previewElapsed, setPreviewElapsed] = useState(0);
  const [previewStage, setPreviewStage] = useState('');
  const [takeVersion, setTakeVersion] = useState(0);
  const [previewNotice, setPreviewNotice] = useState<string | null>(null);
  const stopAt = useRef<number | null>(null);
  const jobSub = useJobSubscription();
  const lb = useLightbox();

  useEffect(() => {
    if (!previewRunning) {
      setPreviewElapsed(0);
      return;
    }
    const id = window.setInterval(() => setPreviewElapsed((s) => s + 1), 1000);
    return () => window.clearInterval(id);
  }, [previewRunning]);

  const loadTakes = useCallback(() => {
    apiFetch<DailiesData>(`/api/projects/${slug}/dailies`)
      .then((d) => {
        const map: Record<string, string> = {};
        for (const g of d.groups) {
          const pick =
            g.takes.find((t) => t.take === g.selected_take && t.mp4_rel) ||
            [...g.takes].reverse().find((t) => t.mp4_rel) ||
            null;
          if (pick?.mp4_rel) map[g.shot_id] = pick.mp4_rel;
        }
        setTakes(map);
      })
      .catch(() => setTakes({}));
  }, [slug]);

  useEffect(() => {
    loadTakes();
  }, [loadTakes, selectedId, refreshTick]);

  useEffect(() => {
    setJustGenerated(false);
    setPreviewNotice(null);
  }, [selectedId]);

  const starts = useMemo(() => {
    let t = 0;
    return shots.map((s) => {
      const len = Number(s.duration_s) || DEFAULT_SHOT_S;
      const seg = { id: s.id, start: t, end: t + len };
      t += len;
      return seg;
    });
  }, [shots]);
  const total = starts.length ? starts[starts.length - 1].end : 0;
  const aligned = !stale && Boolean(animatic && duration && total && Math.abs(duration - total) / total <= ALIGN_TOLERANCE);
  const selected = shots.find((s) => s.id === selectedId) || null;
  const showAnimatic = Boolean(animatic) && !selected;

  const handleQuickVideoPreview = async () => {
    if (!selected) return;
    setPreviewNotice(null);
    setPreviewStage('Ön kontrol yapılıyor...');
    setPreviewRunning(true);
    try {
      const dry = await apiFetch<{
        gates_ok: boolean;
        confirm_token: string | null;
        brief_gate_error?: string;
        h3_gate_error?: string;
        closed_gates?: { ad: string; sorun: string }[];
        estimated_minutes?: number;
      }>(`/api/projects/${slug}/shoot/dry-run`, {
        method: 'POST',
        body: JSON.stringify({ katman: 'taslak', adim: 4, sadece: selected.id, onizleme: true, zorla: true }),
      });
      if (!dry.gates_ok || !dry.confirm_token) {
        const reasons = [
          dry.brief_gate_error,
          dry.h3_gate_error,
          ...(dry.closed_gates || []).map((g) => `${g.ad}: ${g.sorun}`),
        ].filter(Boolean);
        setPreviewNotice(reasons.join(' · ') || 'Önizleme için onay kapıları eksik.');
        setPreviewRunning(false);
        setPreviewStage('');
        return;
      }
      setPreviewStage('GPU hazırlanıyor...');
      const started = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/shoot/start`, {
        method: 'POST',
        body: JSON.stringify({
          katman: 'taslak',
          adim: 4,
          sadece: selected.id,
          onizleme: true,
          zorla: true,
          confirm_token: dry.confirm_token,
          auto_manage_mlx: true,
        }),
      });
      onJobStarted?.(started.job_id);
      notify?.(`${selected.id}: Taslak video önizlemesi başladı (~${dry.estimated_minutes ?? 1.5} dk)...`);
      jobSub.subscribe(started.job_id, (ev) => {
        if (ev.type === 'log' && ev.line) {
          const ln = ev.line.trim();
          if (ln) setPreviewStage(ln.slice(0, 68));
        }
        if (ev.type === 'done' || ev.type === 'error') {
          setPreviewRunning(false);
          setPreviewStage('');
          if (ev.exit_code === 0) {
            setJustGenerated(true);
            setTakeVersion((v) => v + 1);
            loadTakes();
            notify?.(`${selected.id}: Taslak video önizlemesi hazır.`);
          } else {
            setPreviewNotice(`Taslak video önizlemesi tamamlanamadı (kod ${ev.exit_code ?? '?'}). Günlüğe bakın.`);
          }
        }
      });
    } catch (err) {
      setPreviewRunning(false);
      setPreviewStage('');
      if (isBusyConflictError(err)) {
        setPreviewNotice(err.message);
      } else {
        setPreviewNotice(err instanceof Error ? err.message : 'Video önizlemesi başlatılamadı');
      }
    }
  };

  useEffect(() => {
    if (!showAnimatic || !aligned || !selectedId || !video.current) return;
    const seg = starts.find((s) => s.id === selectedId);
    if (!seg) return;
    video.current.currentTime = seg.start + 0.01;
    stopAt.current = seg.end;
    video.current.play().catch(() => undefined);
  }, [selectedId, aligned, showAnimatic, starts]);

  const onTime = () => {
    const v = video.current;
    if (v && stopAt.current !== null && v.currentTime >= stopAt.current) {
      v.pause();
      stopAt.current = null;
    }
  };

  if (!animatic && !selected) return null;

  const selectedTake = selected
    ? (selected.engine === 'kod' && selected.latest_kod_mp4
      ? selected.latest_kod_mp4
      : (takes[selected.id] || selected.latest_kod_mp4))
    : undefined;
  const endFrame = selectedIntent?.end_keyframe || null;
  const imgQ = refreshTick ? `?v=${refreshTick}` : '';
  const lbFrames = selected ? [
    ...(selected.keyframe ? [{ src: `${mediaUrl(slug, selected.keyframe)}${imgQ}`, caption: `${selected.id} · İlk Kare` }] : []),
    ...(endFrame ? [{ src: `${mediaUrl(slug, endFrame)}${imgQ}`, caption: `${selected.id} · Son Kare` }] : []),
  ] : [];
  const canQuickPreview = Boolean(selected && selected.keyframe && selected.engine !== 'kod');

  const title = showAnimatic
    ? `Animatik: ${animatic?.name}`
    : `${selected?.id}${selected?.purpose ? ` · ${selected.purpose}` : ''}`;

  return (
    <div className="panel shot-viewer" style={{ marginBottom: 12 }}>
      {lb.node}
      <div className="panel-title">
        <span>{title}</span>
        <span className="actions-row" style={{ gap: 8 }}>
          {previewRunning && (
            <span className="preview-loading-pill" role="status" aria-live="polite" title={previewStage || 'Üretim sürüyor'}>
              <span className="preview-loading-track"><span className="preview-loading-bar" /></span>
              <span className="mono">{Math.floor(previewElapsed / 60)}:{String(previewElapsed % 60).padStart(2, '0')}</span>
              {previewStage && <span className="preview-loading-text">{previewStage}</span>}
            </span>
          )}
          {selected && canQuickPreview && (
            <button
              type="button"
              className="btn btn-sm btn-primary"
              disabled={previewRunning}
              onClick={handleQuickVideoPreview}
            >
              {previewRunning ? 'Video üretiliyor...' : 'Taslak Video Önizle (4 adım)'}
            </button>
          )}
          {selected && animatic && (
            <button type="button" className="btn btn-sm" onClick={onClearSelection}>Animatiğe dön</button>
          )}
          {selected && !animatic && (
            <button type="button" className="btn btn-sm btn-ghost" onClick={onClearSelection}>Seçimi Kapat</button>
          )}
          {showAnimatic && animatic && (
            <button type="button" className="btn btn-sm" onClick={() => onReveal(animatic.rel_path)}>Finder&apos;da göster</button>
          )}
        </span>
      </div>
      {previewNotice && (
        <div className="banner-warn" role="status" style={{ marginBottom: 8 }}>
          <span>{previewNotice}</span>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setPreviewNotice(null)}>Kapat</button>
        </div>
      )}
      {showAnimatic && animatic ? (
        <>
          <div className="viewer-stage">
            <video ref={video} controls preload="metadata" className="viewer-media" src={mediaUrl(slug, animatic.rel_path)}
              onLoadedMetadata={(e) => setDuration(e.currentTarget.duration)} onTimeUpdate={onTime}
              onPlay={() => { if (!selectedId) stopAt.current = null; }} />
          </div>
          {animatic && duration !== null && !aligned && !stale && (
            <p className="hint">
              Bu animatik plan sırasıyla birebir örtüşmüyor ({duration.toFixed(1)} sn, planların toplamı {total.toFixed(1)} sn);
              bir karta tıklayınca o plan burada 3 sütunlu ön izlemede açılır.
            </p>
          )}
        </>
      ) : selected ? (
        <div className="shot-viewer-triptych">
          <div className="triptych-col">
            <div className="triptych-label">
              <span>1 · İlk Kare</span>
              {selected.keyframe && <span className="mono">{selected.keyframe_size || ''}</span>}
            </div>
            <div className={`triptych-stage ${ratioClass}`}>
              {selected.keyframe ? (
                <>
                  <img
                    key={`${selected.keyframe}-${refreshTick}`}
                    src={`${mediaUrl(slug, selected.keyframe)}${imgQ}`}
                    alt={`${selected.id} ilk kare`}
                  />
                  <div className="triptych-corner-actions">
                    {onRegionalEdit && (
                      <button
                        type="button"
                        className="zoom-btn"
                        style={{ position: 'static' }}
                        onClick={() => onRegionalEdit(selected, selected.keyframe!)}
                        title="İlk karede bölgesel düzeltme yap"
                      >
                        Düzelt
                      </button>
                    )}
                    <button
                      type="button"
                      className="zoom-btn"
                      style={{ position: 'static' }}
                      onClick={() => lb.open(lbFrames, 0, selected.id)}
                      aria-label={`${selected.id} ilk karesini büyük pencerede aç`}
                      title="Büyüt"
                    >
                      ⤢
                    </button>
                  </div>
                </>
              ) : (
                <div className="triptych-empty">İlk kare bekleniyor</div>
              )}
            </div>
          </div>

          <div className="triptych-col triptych-col-center">
            <div className="triptych-label">
              <span>2 · Video Ön İzleme</span>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                {selectedTake && <span className="mono">{selectedTake.split('/').pop()}</span>}
                {selectedTake && canQuickPreview && (
                  <button
                    type="button"
                    className="btn btn-sm"
                    style={{ padding: '1px 7px', fontSize: 11 }}
                    disabled={previewRunning}
                    onClick={handleQuickVideoPreview}
                    title="Yeni taslak video önizlemesi üret (4 adım)"
                  >
                    {previewRunning ? 'Üretiliyor…' : 'Yeniden üret'}
                  </button>
                )}
              </span>
            </div>
            <div className={`triptych-stage ${ratioClass}`}>
              {selectedTake ? (
                <>
                  <video
                    key={`${selectedTake}-${takeVersion}`}
                    src={`${mediaUrl(slug, selectedTake)}${takeVersion ? `?v=${takeVersion}` : ''}`}
                    controls
                    autoPlay={justGenerated}
                    playsInline
                    preload="metadata"
                  />
                  {previewRunning && (
                    <div className="triptych-busy-overlay">
                      <span className="preview-loading-track"><span className="preview-loading-bar" /></span>
                      <span>Yeni taslak video üretiliyor ({Math.floor(previewElapsed / 60)}:{String(previewElapsed % 60).padStart(2, '0')})...</span>
                    </div>
                  )}
                </>
              ) : (
                <div className="triptych-empty">
                  {previewRunning ? (
                    <>
                      <span className="preview-loading-track" style={{ width: 140 }}><span className="preview-loading-bar" /></span>
                      <span>Taslak video üretiliyor ({Math.floor(previewElapsed / 60)}:{String(previewElapsed % 60).padStart(2, '0')})...</span>
                    </>
                  ) : (
                    <>
                      <span>Henüz video çekilmedi</span>
                      {canQuickPreview && (
                        <button
                          type="button"
                          className="btn btn-sm btn-primary"
                          onClick={handleQuickVideoPreview}
                        >
                          Taslak Video Önizle (4 adım)
                        </button>
                      )}
                    </>
                  )}
                </div>
              )}
            </div>
          </div>

          <div className="triptych-col">
            <div className="triptych-label">
              <span>3 · Son Kare (FLF2V)</span>
              {selectedIntent?.two_frame && !endFrame && <span className="triptych-badge-warn">eksik</span>}
            </div>
            <div className={`triptych-stage ${ratioClass}`}>
              {endFrame ? (
                <>
                  <img
                    key={`${endFrame}-${refreshTick}`}
                    src={`${mediaUrl(slug, endFrame)}${imgQ}`}
                    alt={`${selected.id} son kare`}
                  />
                  <div className="triptych-corner-actions">
                    {onRegionalEdit && (
                      <button
                        type="button"
                        className="zoom-btn"
                        style={{ position: 'static' }}
                        onClick={() => onRegionalEdit(selected, endFrame)}
                        title="Son karede bölgesel düzeltme yap"
                      >
                        Düzelt
                      </button>
                    )}
                    <button
                      type="button"
                      className="zoom-btn"
                      style={{ position: 'static' }}
                      onClick={() => lb.open(lbFrames, Math.max(lbFrames.length - 1, 0), selected.id)}
                      aria-label={`${selected.id} son karesini büyük pencerede aç`}
                      title="Büyüt"
                    >
                      ⤢
                    </button>
                  </div>
                </>
              ) : (
                <div className="triptych-empty">
                  {selectedIntent?.two_frame
                    ? 'Son kare bekleniyor (alttan üretin)'
                    : 'Tek kare (I2V) · Son kare opsiyonel'}
                </div>
              )}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}

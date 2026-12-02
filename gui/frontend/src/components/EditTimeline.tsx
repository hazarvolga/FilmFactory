import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { mediaUrl } from '../api';
import type { EditAudioLayer, EditClip, EditClipMeta } from '../types';
import { Select } from './ui/Select';

interface Props {
  slug: string;
  fps: number;
  klipler: EditClip[];
  clipMeta: EditClipMeta[];
  ses: EditAudioLayer[];
  overlayShots?: string[];
  currentTime: number;
  isPlaying?: boolean;
  saving: boolean;
  onSeek: (sec: number) => void;
  onTogglePlay?: () => void;
  onSave: (klipler: EditClip[], ses: EditAudioLayer[], renderAfter: boolean) => Promise<void>;
}

interface PlacedClip {
  index: number;
  clip: EditClip;
  meta: EditClipMeta | undefined;
  giris: number;
  cikis: number;
  toplamKare: number;
  startSec: number;
  durSec: number;
  gecisSn: number;
}

interface TimelineSnapshot {
  klipler: EditClip[];
  ses: EditAudioLayer[];
}

type Selection =
  | { kind: 'video'; index: number }
  | { kind: 'audio'; index: number }
  | null;

const AUDIO_LANES: { rol: string; label: string; cls: string }[] = [
  { rol: 'music', label: 'A1 Müzik', cls: 'tl-music' },
  { rol: 'effects', label: 'A2 Efekt', cls: 'tl-effects' },
  { rol: 'ambience', label: 'A3 Ortam', cls: 'tl-ambience' },
];

const ZOOM_LEVELS = [100, 150, 200, 300] as const;
const MAX_HISTORY = 50;
const MIN_CLIP_FRAMES = 4;

function snapSec(sec: number): number {
  return Math.round(sec * 20) / 20;
}

export function EditTimeline({
  slug,
  fps,
  klipler,
  clipMeta,
  ses,
  overlayShots = [],
  currentTime,
  isPlaying = false,
  saving,
  onSeek,
  onTogglePlay,
  onSave,
}: Props) {
  const [draft, setDraft] = useState<EditClip[]>(klipler);
  const [draftSes, setDraftSes] = useState<EditAudioLayer[]>(ses);
  const [past, setPast] = useState<TimelineSnapshot[]>([]);
  const [future, setFuture] = useState<TimelineSnapshot[]>([]);
  const [selection, setSelection] = useState<Selection>(
    klipler.length > 0 ? { kind: 'video', index: 0 } : null,
  );
  const [dirty, setDirty] = useState(false);
  const [zoomIdx, setZoomIdx] = useState(0);
  const [dragFromIdx, setDragFromIdx] = useState<number | null>(null);
  const [dropTargetIdx, setDropTargetIdx] = useState<number | null>(null);

  const draftRef = useRef(draft);
  draftRef.current = draft;
  const draftSesRef = useRef(draftSes);
  draftSesRef.current = draftSes;
  const videoTrackRef = useRef<HTMLDivElement | null>(null);
  const suppressClickRef = useRef(false);

  useEffect(() => {
    setDraft(klipler);
    setDraftSes(ses);
    setPast([]);
    setFuture([]);
    setDirty(false);
    setSelection((prev) => {
      if (prev?.kind === 'audio' && prev.index < ses.length) return prev;
      if (klipler.length === 0) return null;
      if (prev?.kind === 'video' && prev.index < klipler.length) return prev;
      return { kind: 'video', index: 0 };
    });
  }, [klipler, ses]);

  const commitState = useCallback((nextKlipler: EditClip[], nextSes: EditAudioLayer[]) => {
    const snap: TimelineSnapshot = {
      klipler: draftRef.current,
      ses: draftSesRef.current,
    };
    setPast((prev) => [...prev.slice(-(MAX_HISTORY - 1)), snap]);
    setFuture([]);
    setDraft(nextKlipler);
    setDraftSes(nextSes);
    setDirty(true);
  }, []);

  const undo = useCallback(() => {
    setPast((prev) => {
      if (prev.length === 0) return prev;
      const previous = prev[prev.length - 1];
      const currentSnap: TimelineSnapshot = {
        klipler: draftRef.current,
        ses: draftSesRef.current,
      };
      setFuture((f) => [...f.slice(-(MAX_HISTORY - 1)), currentSnap]);
      setDraft(previous.klipler);
      setDraftSes(previous.ses);
      setDirty(true);
      setSelection((sel) => {
        if (!sel) return previous.klipler.length > 0 ? { kind: 'video', index: 0 } : null;
        if (sel.kind === 'video') {
          return previous.klipler.length > 0
            ? { kind: 'video', index: Math.min(sel.index, previous.klipler.length - 1) }
            : null;
        }
        return sel.index < previous.ses.length ? sel : null;
      });
      return prev.slice(0, -1);
    });
  }, []);

  const redo = useCallback(() => {
    setFuture((prev) => {
      if (prev.length === 0) return prev;
      const next = prev[prev.length - 1];
      const currentSnap: TimelineSnapshot = {
        klipler: draftRef.current,
        ses: draftSesRef.current,
      };
      setPast((p) => [...p.slice(-(MAX_HISTORY - 1)), currentSnap]);
      setDraft(next.klipler);
      setDraftSes(next.ses);
      setDirty(true);
      setSelection((sel) => {
        if (!sel) return next.klipler.length > 0 ? { kind: 'video', index: 0 } : null;
        if (sel.kind === 'video') {
          return next.klipler.length > 0
            ? { kind: 'video', index: Math.min(sel.index, next.klipler.length - 1) }
            : null;
        }
        return sel.index < next.ses.length ? sel : null;
      });
      return prev.slice(0, -1);
    });
  }, []);

  const metaByShot = useMemo(() => {
    const m = new Map<string, EditClipMeta>();
    for (const cm of clipMeta) {
      if (cm.shot) m.set(cm.shot, cm);
    }
    return m;
  }, [clipMeta]);

  const overlaySet = useMemo(() => new Set(overlayShots), [overlayShots]);

  const { placed, totalSec } = useMemo(() => {
    const list: PlacedClip[] = [];
    let t = 0;
    for (let i = 0; i < draft.length; i += 1) {
      const c = draft[i];
      const meta = c.shot ? metaByShot.get(c.shot) : undefined;
      const toplamKare = Math.max(meta?.toplam_kare || 90, c.cikis || 0, 24);
      const giris = Math.max(0, Math.min(c.giris ?? 0, toplamKare - 1));
      const cikis = Math.max(giris + 1, Math.min(c.cikis ?? toplamKare, toplamKare));
      const durSec = (cikis - giris) / fps;
      const gecisSn =
        i > 0 && (c.gecis === 'dissolve' || c.gecis === 'fade') && (c.gecis_sn || 0) > 0
          ? Math.min(c.gecis_sn || 0.25, durSec * 0.4)
          : 0;
      const startSec = Math.max(0, t - gecisSn);
      list.push({ index: i, clip: c, meta, giris, cikis, toplamKare, startSec, durSec, gecisSn });
      t = startSec + durSec;
    }
    return { placed: list, totalSec: Math.max(t, 0.5) };
  }, [draft, metaByShot, fps]);

  const pct = useCallback(
    (sec: number) => `${Math.min(100, Math.max(0, (sec / totalSec) * 100))}%`,
    [totalSec],
  );

  const splitCandidate = useMemo(() => {
    for (const p of placed) {
      if (currentTime > p.startSec && currentTime < p.startSec + p.durSec) {
        const splitFrame = p.giris + Math.round((currentTime - p.startSec) * fps);
        if (splitFrame >= p.giris + MIN_CLIP_FRAMES && p.cikis - splitFrame >= MIN_CLIP_FRAMES) {
          return { placed: p, splitFrame };
        }
      }
    }
    return null;
  }, [placed, currentTime, fps]);

  const splitAtPlayhead = useCallback(() => {
    if (!splitCandidate) return;
    const { placed: p, splitFrame } = splitCandidate;
    const left: EditClip = { ...p.clip, giris: p.giris, cikis: splitFrame };
    const right: EditClip = {
      ...p.clip,
      giris: splitFrame,
      cikis: p.cikis,
      gecis: undefined,
      gecis_sn: undefined,
    };
    const next = [...draftRef.current];
    next.splice(p.index, 1, left, right);
    commitState(next, draftSesRef.current);
    setSelection({ kind: 'video', index: p.index + 1 });
  }, [splitCandidate, commitState]);

  const canDeleteSelected =
    selection?.kind === 'audio' || (selection?.kind === 'video' && draft.length > 1);

  const deleteSelected = useCallback(() => {
    if (!selection) return;
    if (selection.kind === 'video') {
      if (draftRef.current.length <= 1) return;
      const next = draftRef.current.filter((_, i) => i !== selection.index);
      if (next[0]?.gecis) {
        next[0] = { ...next[0], gecis: undefined, gecis_sn: undefined };
      }
      commitState(next, draftSesRef.current);
      setSelection(
        next.length > 0
          ? { kind: 'video', index: Math.min(selection.index, next.length - 1) }
          : null,
      );
      return;
    }
    const nextSes = draftSesRef.current.filter((_, i) => i !== selection.index);
    commitState(draftRef.current, nextSes);
    setSelection(null);
  }, [selection, commitState]);

  const updateClip = useCallback(
    (idx: number, patch: Partial<EditClip>) => {
      const next = draftRef.current.map((c, i) => (i === idx ? { ...c, ...patch } : c));
      commitState(next, draftSesRef.current);
    },
    [commitState],
  );

  const updateAudio = useCallback(
    (idx: number, patch: Partial<EditAudioLayer>) => {
      const nextSes = draftSesRef.current.map((s, i) => (i === idx ? { ...s, ...patch } : s));
      commitState(draftRef.current, nextSes);
    },
    [commitState],
  );

  const toggleLaneMute = useCallback(
    (rol: string) => {
      const matching = draftSesRef.current.filter((s) => (s.rol || 'other') === rol);
      if (matching.length === 0) return;
      const allMuted = matching.every((s) => Boolean(s.muted));
      const nextSes = draftSesRef.current.map((s) =>
        (s.rol || 'other') === rol ? { ...s, muted: !allMuted } : s,
      );
      commitState(draftRef.current, nextSes);
    },
    [commitState],
  );

  const toggleTransition = (idx: number) => {
    if (idx <= 0) return;
    const cur = draft[idx];
    const hasDissolve = cur.gecis === 'dissolve' || cur.gecis === 'fade';
    const curSn = cur.gecis_sn || 0;
    if (!hasDissolve) {
      updateClip(idx, { gecis: 'dissolve', gecis_sn: 0.25 });
    } else if (curSn < 0.4) {
      updateClip(idx, { gecis: 'dissolve', gecis_sn: 0.5 });
    } else {
      updateClip(idx, { gecis: undefined, gecis_sn: undefined });
    }
  };

  const moveClipTo = useCallback(
    (fromIdx: number, toIdx: number) => {
      if (fromIdx === toIdx || fromIdx < 0 || toIdx < 0 || toIdx >= draftRef.current.length) return;
      const next = [...draftRef.current];
      const [item] = next.splice(fromIdx, 1);
      next.splice(toIdx, 0, item);
      if (next[0]?.gecis) {
        next[0] = { ...next[0], gecis: undefined, gecis_sn: undefined };
      }
      commitState(next, draftSesRef.current);
      setSelection({ kind: 'video', index: toIdx });
    },
    [commitState],
  );

  const moveClip = (idx: number, dir: -1 | 1) => {
    moveClipTo(idx, idx + dir);
  };

  const handleTrackClick = (e: React.MouseEvent<HTMLDivElement>) => {
    if (suppressClickRef.current) {
      suppressClickRef.current = false;
      return;
    }
    const rect = e.currentTarget.getBoundingClientRect();
    if (rect.width <= 0) return;
    const ratio = Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width));
    onSeek(ratio * totalSec);
  };

  // Klavye kısayolları: Space, S, Delete/Backspace, Cmd/Ctrl+Z, Cmd/Ctrl+Shift+Z
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.tagName === 'SELECT' ||
          target.isContentEditable)
      ) {
        return;
      }

      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'z') {
        e.preventDefault();
        if (e.shiftKey) {
          redo();
        } else {
          undo();
        }
        return;
      }

      if (e.metaKey || e.ctrlKey || e.altKey) return;

      if (e.code === 'Space') {
        if (onTogglePlay) {
          e.preventDefault();
          onTogglePlay();
        }
      } else if (e.key.toLowerCase() === 's') {
        if (splitCandidate) {
          e.preventDefault();
          splitAtPlayhead();
        }
      } else if (e.key === 'Delete' || e.key === 'Backspace') {
        if (canDeleteSelected) {
          e.preventDefault();
          deleteSelected();
        }
      }
    };

    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [onTogglePlay, splitCandidate, splitAtPlayhead, canDeleteSelected, deleteSelected, undo, redo]);

  // V1 klip kenar kırpma (pointer drag)
  const startClipTrim = (
    e: React.PointerEvent<HTMLSpanElement>,
    p: PlacedClip,
    edge: 'left' | 'right',
  ) => {
    e.stopPropagation();
    e.preventDefault();
    const trackEl = videoTrackRef.current;
    if (!trackEl) return;
    const trackWidth = trackEl.getBoundingClientRect().width;
    if (trackWidth <= 0) return;

    const startX = e.clientX;
    const origGiris = p.giris;
    const origCikis = p.cikis;
    const snapBefore: TimelineSnapshot = {
      klipler: draftRef.current,
      ses: draftSesRef.current,
    };
    let moved = false;

    const onMove = (ev: PointerEvent) => {
      const dx = ev.clientX - startX;
      if (!moved && Math.abs(dx) < 2) return;
      if (!moved) {
        moved = true;
        suppressClickRef.current = true;
        setPast((prev) => [...prev.slice(-(MAX_HISTORY - 1)), snapBefore]);
        setFuture([]);
        setDirty(true);
      }
      const deltaFrames = Math.round((dx / trackWidth) * totalSec * fps);
      setDraft((prev) =>
        prev.map((c, idx) => {
          if (idx !== p.index) return c;
          if (edge === 'left') {
            const nextGiris = Math.max(0, Math.min(origGiris + deltaFrames, origCikis - MIN_CLIP_FRAMES));
            return { ...c, giris: nextGiris };
          }
          const nextCikis = Math.max(
            origGiris + MIN_CLIP_FRAMES,
            Math.min(origCikis + deltaFrames, p.toplamKare),
          );
          return { ...c, cikis: nextCikis };
        }),
      );
    };

    const onUp = () => {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      if (moved) {
        setTimeout(() => {
          suppressClickRef.current = false;
        }, 0);
      }
    };

    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
  };

  // Ses bloğu yatay kaydırma veya sağ kenar süre kırpma (pointer drag)
  const startAudioDrag = (
    e: React.PointerEvent<HTMLElement>,
    globalIdx: number,
    mode: 'move' | 'trim',
  ) => {
    e.stopPropagation();
    e.preventDefault();
    const trackEl = e.currentTarget.closest('.nle-audio-track') as HTMLElement | null;
    if (!trackEl) return;
    const trackWidth = trackEl.getBoundingClientRect().width;
    if (trackWidth <= 0) return;

    const item = draftSesRef.current[globalIdx];
    if (!item) return;
    const startX = e.clientX;
    const origAt = item.at ?? 0;
    const origSure = item.sure ?? Math.max(0.5, totalSec - origAt);
    const snapBefore: TimelineSnapshot = {
      klipler: draftRef.current,
      ses: draftSesRef.current,
    };
    let moved = false;

    setSelection({ kind: 'audio', index: globalIdx });

    const onMove = (ev: PointerEvent) => {
      const dx = ev.clientX - startX;
      if (!moved && Math.abs(dx) < 2) return;
      if (!moved) {
        moved = true;
        suppressClickRef.current = true;
        setPast((prev) => [...prev.slice(-(MAX_HISTORY - 1)), snapBefore]);
        setFuture([]);
        setDirty(true);
      }
      const deltaSec = (dx / trackWidth) * totalSec;
      setDraftSes((prev) =>
        prev.map((s, idx) => {
          if (idx !== globalIdx) return s;
          if (mode === 'move') {
            return { ...s, at: Math.max(0, snapSec(origAt + deltaSec)) };
          }
          return { ...s, sure: Math.max(0.2, snapSec(origSure + deltaSec)) };
        }),
      );
    };

    const onUp = () => {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      if (moved) {
        setTimeout(() => {
          suppressClickRef.current = false;
        }, 0);
      }
    };

    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
  };

  const audioLanes = useMemo(() => {
    const known = new Set(AUDIO_LANES.map((l) => l.rol));
    const lanes = AUDIO_LANES.map((lane) => ({
      ...lane,
      items: draftSes
        .map((item, globalIdx) => ({ item, globalIdx }))
        .filter(({ item }) => item.rol === lane.rol),
    })).filter((l) => l.items.length > 0);

    const otherItems = draftSes
      .map((item, globalIdx) => ({ item, globalIdx }))
      .filter(({ item }) => !item.rol || !known.has(item.rol));
    if (otherItems.length > 0) {
      lanes.push({
        rol: 'other',
        label: 'A4 Diğer',
        cls: 'tl-ambience',
        items: otherItems,
      });
    }
    return lanes;
  }, [draftSes]);

  const zoom = ZOOM_LEVELS[zoomIdx];

  const ticks = useMemo(() => {
    const step =
      zoom >= 200
        ? totalSec <= 20
          ? 0.5
          : 1
        : totalSec <= 12
          ? 1
          : totalSec <= 30
            ? 2
            : 5;
    const arr: number[] = [];
    for (let s = 0; s <= totalSec + 0.001; s += step) {
      arr.push(Math.round(s * 10) / 10);
    }
    return arr;
  }, [totalSec, zoom]);

  const activeVideo =
    selection?.kind === 'video' ? placed[selection.index] ?? null : null;
  const activeAudio =
    selection?.kind === 'audio' && selection.index < draftSes.length
      ? { index: selection.index, item: draftSes[selection.index] }
      : null;

  return (
    <div className="panel nle-panel">
      <div className="panel-title">
        <span>
          Zaman Çizelgesi ({placed.length} plan · {totalSec.toFixed(2)} sn · {fps} fps)
          {dirty && <span className="cast-chip st-review" style={{ marginLeft: 8 }}>Kaydedilmedi</span>}
        </span>
        <div className="actions-row" style={{ gap: 6 }}>
          <span className="mono hint" style={{ fontSize: 12 }}>
            {currentTime.toFixed(2)}s / {totalSec.toFixed(2)}s
          </span>
          {dirty && (
            <>
              <button
                type="button"
                className="btn btn-sm"
                disabled={saving}
                onClick={() => {
                  setDraft(klipler);
                  setDraftSes(ses);
                  setPast([]);
                  setFuture([]);
                  setDirty(false);
                }}
              >
                Vazgeç
              </button>
              <button
                type="button"
                className="btn btn-sm"
                disabled={saving}
                onClick={() => onSave(draft, draftSes, false)}
              >
                {saving ? 'Kaydediliyor...' : 'Kaydet'}
              </button>
              <button
                type="button"
                className="btn btn-sm btn-primary"
                disabled={saving}
                onClick={() => onSave(draft, draftSes, true)}
              >
                Kaydet ve Kurguyu Güncelle
              </button>
            </>
          )}
        </div>
      </div>

      {placed.length === 0 ? (
        <p className="hint">
          Henüz zaman çizelgesinde klip yok. Yukarıdan &quot;Seçili take&apos;lerden doldur&quot; butonuna basabilirsiniz.
        </p>
      ) : (
        <>
          {/* NLE Araç Çubuğu */}
          <div className="nle-toolbar">
            <div className="nle-toolbar-group">
              <button
                type="button"
                className="btn btn-sm"
                disabled={!onTogglePlay}
                onClick={() => onTogglePlay?.()}
                title="Oynat / Duraklat (Boşluk)"
              >
                {isPlaying ? '⏸ Duraklat' : '▶ Oynat'}
              </button>
              <button
                type="button"
                className="btn btn-sm"
                disabled={!splitCandidate}
                onClick={splitAtPlayhead}
                title="Oynatma başlığında klibi ikiye böl (S)"
              >
                ✂ Böl (S)
              </button>
              <button
                type="button"
                className="btn btn-sm"
                disabled={!canDeleteSelected}
                onClick={deleteSelected}
                title="Seçili klip veya ses bloğunu sil (Delete)"
              >
                Sil (Del)
              </button>
            </div>

            <div className="nle-toolbar-group">
              <button
                type="button"
                className="btn btn-sm"
                disabled={past.length === 0}
                onClick={undo}
                title="Geri Al (Cmd/Ctrl+Z)"
              >
                ↶ Geri Al
              </button>
              <button
                type="button"
                className="btn btn-sm"
                disabled={future.length === 0}
                onClick={redo}
                title="İleri Al (Cmd/Ctrl+Shift+Z)"
              >
                ↷ İleri Al
              </button>
            </div>

            <div className="nle-toolbar-group" style={{ marginLeft: 'auto' }}>
              <button
                type="button"
                className="btn btn-sm"
                disabled={zoomIdx === 0}
                onClick={() => setZoomIdx((i) => Math.max(0, i - 1))}
                title="Uzaklaştır"
              >
                −
              </button>
              <span className="mono nle-zoom-badge">{zoom}%</span>
              <button
                type="button"
                className="btn btn-sm"
                disabled={zoomIdx === ZOOM_LEVELS.length - 1}
                onClick={() => setZoomIdx((i) => Math.min(ZOOM_LEVELS.length - 1, i + 1))}
                title="Yakınlaştır"
              >
                +
              </button>
            </div>
          </div>

          {/* Sabit sol kanal etiketleri + yatay kaydırılabilir zoom kanalları */}
          <div className="nle-layout">
            <div className="nle-labels">
              <div className="nle-label-cell nle-h-ruler">
                <span className="tl-label mono">Zaman</span>
              </div>
              <div className="nle-label-cell nle-h-v2">
                <span className="tl-label">V2 Katman</span>
              </div>
              <div className="nle-label-cell nle-h-v1">
                <span className="tl-label">V1 Video</span>
              </div>
              {audioLanes.map((lane) => {
                const allMuted = lane.items.every((r) => Boolean(r.item.muted));
                return (
                  <div key={lane.rol} className="nle-label-cell nle-h-audio">
                    <div className="nle-lane-head">
                      <span className="tl-label">{lane.label}</span>
                      <button
                        type="button"
                        className={`nle-mute-btn${allMuted ? ' is-muted' : ''}`}
                        onClick={() => toggleLaneMute(lane.rol)}
                        title={allMuted ? `${lane.label} sesini aç` : `${lane.label} kanalını sessize al`}
                      >
                        M
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="nle-scroll-wrap">
              <div className="nle-tracks-inner" style={{ width: `${zoom}%` }}>
                {/* Zaman cetveli */}
                <div
                  className="nle-ruler nle-h-ruler"
                  onClick={handleTrackClick}
                  title="Oynatma konumuna atlamak için tıklayın"
                >
                  {ticks.map((t) => (
                    <span key={t} className="nle-tick" style={{ left: pct(t) }}>
                      {t}s
                    </span>
                  ))}
                  <span className="nle-playhead" style={{ left: pct(currentTime) }} />
                </div>

                {/* V2 Katman / B-Roll */}
                <div className="nle-v2-track nle-h-v2" onClick={handleTrackClick}>
                  {overlaySet.size === 0 ? (
                    <span className="nle-v2-empty">Hazır V2 overlay yok</span>
                  ) : (
                    placed
                      .filter((p) => p.clip.shot && overlaySet.has(p.clip.shot))
                      .map((p) => (
                        <span
                          key={`v2-${p.clip.shot}-${p.index}`}
                          className="nle-v2-chip mono"
                          style={{ left: pct(p.startSec), width: pct(p.durSec) }}
                          title={`V2 Katman: ${p.clip.shot} (${p.startSec.toFixed(2)}s–${(p.startSec + p.durSec).toFixed(2)}s)`}
                        >
                          ✦ {p.clip.shot}
                        </span>
                      ))
                  )}
                  <span className="nle-playhead" style={{ left: pct(currentTime) }} />
                </div>

                {/* V1 Video Kanalı */}
                <div
                  ref={videoTrackRef}
                  className="nle-video-track nle-h-v1"
                  onClick={handleTrackClick}
                >
                  {placed.map((p) => {
                    const thumb = p.meta?.thumb_rel_path ? mediaUrl(slug, p.meta.thumb_rel_path) : null;
                    const isSelected = selection?.kind === 'video' && selection.index === p.index;
                    const isDropTarget = dropTargetIdx === p.index && dragFromIdx !== p.index;
                    return (
                      <div
                        key={`${p.clip.shot}-${p.index}`}
                        draggable
                        onDragStart={(e) => {
                          setDragFromIdx(p.index);
                          e.dataTransfer.effectAllowed = 'move';
                          e.dataTransfer.setData('text/plain', String(p.index));
                        }}
                        onDragOver={(e) => {
                          e.preventDefault();
                          e.dataTransfer.dropEffect = 'move';
                          if (dropTargetIdx !== p.index) setDropTargetIdx(p.index);
                        }}
                        onDragLeave={() => {
                          if (dropTargetIdx === p.index) setDropTargetIdx(null);
                        }}
                        onDrop={(e) => {
                          e.preventDefault();
                          e.stopPropagation();
                          const from = dragFromIdx ?? Number(e.dataTransfer.getData('text/plain'));
                          if (Number.isInteger(from) && from !== p.index) {
                            moveClipTo(from, p.index);
                          }
                          setDragFromIdx(null);
                          setDropTargetIdx(null);
                        }}
                        onDragEnd={() => {
                          setDragFromIdx(null);
                          setDropTargetIdx(null);
                        }}
                        className={`nle-clip${isSelected ? ' is-selected' : ''}${isDropTarget ? ' is-drop-target' : ''}`}
                        style={{
                          left: pct(p.startSec),
                          width: pct(p.durSec),
                          backgroundImage: thumb
                            ? `linear-gradient(rgba(16,18,24,0.7), rgba(16,18,24,0.7)), url(${thumb})` /* düz karartma: küçük resim üstünde yazı okunur, temada gradyan yok */
                            : undefined,
                        }}
                        onClick={(e) => {
                          e.stopPropagation();
                          if (suppressClickRef.current) {
                            suppressClickRef.current = false;
                            return;
                          }
                          setSelection({ kind: 'video', index: p.index });
                          onSeek(p.startSec + 0.02);
                        }}
                        title={`${p.clip.shot} · ${p.durSec.toFixed(2)}s (${p.giris}–${p.cikis} kare)${p.meta?.notes_tr ? ` · ${p.meta.notes_tr}` : ''}`}
                      >
                        <span
                          className="nle-trim-handle left"
                          onPointerDown={(e) => startClipTrim(e, p, 'left')}
                          onClick={(e) => e.stopPropagation()}
                          title="Giriş noktasını kırpmak için sürükleyin"
                        />
                        <span className="nle-clip-id mono">{p.clip.shot}</span>
                        <span className="nle-clip-dur mono">{p.durSec.toFixed(1)}s</span>
                        <span
                          className="nle-trim-handle right"
                          onPointerDown={(e) => startClipTrim(e, p, 'right')}
                          onClick={(e) => e.stopPropagation()}
                          title="Çıkış noktasını kırpmak için sürükleyin"
                        />
                      </div>
                    );
                  })}

                  {/* Klipler arası tıklanabilir geçiş rozetleri */}
                  {placed.slice(1).map((p) => {
                    const isDissolve = p.gecisSn > 0;
                    return (
                      <button
                        key={`tr-${p.index}`}
                        type="button"
                        className={`nle-trans-badge${isDissolve ? ' is-dissolve' : ''}`}
                        style={{ left: pct(p.startSec + p.gecisSn / 2) }}
                        onClick={(e) => {
                          e.stopPropagation();
                          toggleTransition(p.index);
                        }}
                        title={
                          isDissolve
                            ? `Dissolve ${p.gecisSn.toFixed(2)} sn — değiştirmek için tıklayın`
                            : 'Kesme (Cut) — Dissolve eklemek için tıklayın'
                        }
                      >
                        {isDissolve ? `◐ ${p.gecisSn.toFixed(2)}s` : '✂'}
                      </button>
                    );
                  })}

                  <span className="nle-playhead" style={{ left: pct(currentTime) }} />
                </div>

                {/* A1/A2/A3 Ses Kanalları */}
                {audioLanes.map((lane) => (
                  <div
                    key={lane.rol}
                    className="tl-track nle-audio-track nle-h-audio"
                    onClick={handleTrackClick}
                  >
                    {lane.items.map(({ item: s, globalIdx }) => {
                      const at = s.at ?? 0;
                      const width = s.sure ? pct(s.sure) : `calc(100% - ${pct(at)})`;
                      const isSelected = selection?.kind === 'audio' && selection.index === globalIdx;
                      const shortName = s.ad || s.dosya?.split('/').pop() || lane.label;
                      return (
                        <div
                          key={`${lane.rol}-${globalIdx}-${shortName}`}
                          className={`tl-bar nle-audio-bar ${lane.cls}${isSelected ? ' is-selected' : ''}${s.muted ? ' is-muted' : ''}`}
                          style={{ left: pct(at), width }}
                          onPointerDown={(e) => startAudioDrag(e, globalIdx, 'move')}
                          onClick={(e) => {
                            e.stopPropagation();
                            setSelection({ kind: 'audio', index: globalIdx });
                          }}
                          title={`${s.not ? `${s.not} · ` : ''}${shortName} · ${at.toFixed(2)}s${s.sure ? ` · ${s.sure.toFixed(2)} sn` : ''}${s.gain_db != null ? ` · ${s.gain_db} dB` : ''}${s.muted ? ' · SESSİZ' : ''}`}
                        >
                          <span className="nle-audio-label mono">{shortName}</span>
                          <span
                            className="nle-audio-trim"
                            onPointerDown={(e) => startAudioDrag(e, globalIdx, 'trim')}
                            onClick={(e) => e.stopPropagation()}
                            title="Ses süresini kırpmak için sürükleyin"
                          />
                        </div>
                      );
                    })}
                    <span className="nle-playhead" style={{ left: pct(currentTime) }} />
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Seçili V1 klip ince ayar şeridi */}
          {activeVideo && (
            <div className="nle-inspector">
              <div className="nle-inspector-head">
                <strong className="mono">{activeVideo.clip.shot}</strong>
                {activeVideo.meta?.notes_tr && <span className="hint">{activeVideo.meta.notes_tr}</span>}
                <span className="hint mono" style={{ marginLeft: 'auto' }}>
                  Toplam: {activeVideo.toplamKare} kare ({(activeVideo.toplamKare / fps).toFixed(2)} sn)
                </span>
              </div>
              <div className="nle-inspector-controls">
                <label className="nle-field">
                  <span>Giriş (kare)</span>
                  <input
                    type="number"
                    className="input-field"
                    min={0}
                    max={activeVideo.cikis - MIN_CLIP_FRAMES}
                    value={activeVideo.giris}
                    onChange={(e) => {
                      const val = Math.max(
                        0,
                        Math.min(Number(e.target.value) || 0, activeVideo.cikis - MIN_CLIP_FRAMES),
                      );
                      updateClip(activeVideo.index, { giris: val });
                    }}
                  />
                </label>
                <label className="nle-field">
                  <span>Çıkış (kare)</span>
                  <input
                    type="number"
                    className="input-field"
                    min={activeVideo.giris + MIN_CLIP_FRAMES}
                    max={activeVideo.toplamKare}
                    value={activeVideo.cikis}
                    onChange={(e) => {
                      const val = Math.max(
                        activeVideo.giris + MIN_CLIP_FRAMES,
                        Math.min(Number(e.target.value) || activeVideo.toplamKare, activeVideo.toplamKare),
                      );
                      updateClip(activeVideo.index, { cikis: val });
                    }}
                  />
                </label>
                {activeVideo.index > 0 && (
                  <label className="nle-field">
                    <span>Giriş Geçişi</span>
                    <Select
                      className="input-field"
                      value={
                        activeVideo.gecisSn > 0
                          ? `dissolve:${activeVideo.gecisSn.toFixed(2)}`
                          : 'cut'
                      }
                      onChange={(v) => {
                        if (v === 'cut') {
                          updateClip(activeVideo.index, { gecis: undefined, gecis_sn: undefined });
                        } else {
                          const sn = Number(v.split(':')[1]) || 0.25;
                          updateClip(activeVideo.index, { gecis: 'dissolve', gecis_sn: sn });
                        }
                      }}
                    >
                      <option value="cut">Kesme (Cut)</option>
                      <option value="dissolve:0.25">Dissolve 0.25 sn (Sinematik)</option>
                      <option value="dissolve:0.50">Dissolve 0.50 sn (Yumuşak)</option>
                      <option value="dissolve:0.75">Dissolve 0.75 sn (Ağır)</option>
                    </Select>
                  </label>
                )}
                <div className="nle-field" style={{ justifyContent: 'flex-end' }}>
                  <span>Sıra &amp; İşlem</span>
                  <div className="actions-row" style={{ gap: 4 }}>
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={activeVideo.index === 0}
                      onClick={() => moveClip(activeVideo.index, -1)}
                    >
                      ← Sola
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={activeVideo.index === placed.length - 1}
                      onClick={() => moveClip(activeVideo.index, 1)}
                    >
                      Sağa →
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={draft.length <= 1}
                      onClick={deleteSelected}
                    >
                      Sil
                    </button>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Seçili ses bloğu ince ayar şeridi */}
          {activeAudio && (
            <div className="nle-inspector">
              <div className="nle-inspector-head">
                <strong className="mono">
                  {activeAudio.item.ad || activeAudio.item.dosya?.split('/').pop() || 'Ses Katmanı'}
                </strong>
                {activeAudio.item.rol && (
                  <span className="cast-chip st-locked">{activeAudio.item.rol}</span>
                )}
                {activeAudio.item.not && <span className="hint">{activeAudio.item.not}</span>}
                <button
                  type="button"
                  className="btn btn-sm"
                  style={{ marginLeft: 'auto' }}
                  onClick={deleteSelected}
                >
                  Ses Bloğunu Sil
                </button>
              </div>
              <div className="nle-inspector-controls">
                <label className="nle-field">
                  <span>Başlangıç (sn)</span>
                  <input
                    type="number"
                    className="input-field"
                    step={0.05}
                    min={0}
                    value={activeAudio.item.at ?? 0}
                    onChange={(e) => {
                      const val = Math.max(0, Number(e.target.value) || 0);
                      updateAudio(activeAudio.index, { at: val });
                    }}
                  />
                </label>
                <label className="nle-field">
                  <span>Süre (sn)</span>
                  <input
                    type="number"
                    className="input-field"
                    step={0.05}
                    min={0.2}
                    placeholder="Otomatik"
                    value={activeAudio.item.sure ?? ''}
                    onChange={(e) => {
                      const raw = e.target.value.trim();
                      updateAudio(activeAudio.index, {
                        sure: raw === '' ? undefined : Math.max(0.2, Number(raw) || 0.2),
                      });
                    }}
                  />
                </label>
                <label className="nle-field">
                  <span>Kazanç (dB)</span>
                  <input
                    type="number"
                    className="input-field"
                    step={0.5}
                    min={-48}
                    max={12}
                    value={activeAudio.item.gain_db ?? 0}
                    onChange={(e) => {
                      const val = Math.max(-48, Math.min(12, Number(e.target.value) || 0));
                      updateAudio(activeAudio.index, { gain_db: val });
                    }}
                  />
                </label>
                <label className="nle-field" style={{ justifyContent: 'flex-end' }}>
                  <span>Durum</span>
                  <span className="cleanup-check" style={{ margin: 0, height: 30 }}>
                    <input
                      type="checkbox"
                      checked={Boolean(activeAudio.item.muted)}
                      onChange={(e) => updateAudio(activeAudio.index, { muted: e.target.checked })}
                    />
                    <span>Sessize Al</span>
                  </span>
                </label>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}

import { useEffect, useMemo, useRef, useState } from 'react';
import { apiFetch, mediaUrl } from '../api';
import type { DailiesData, ShotItem } from '../types';

interface Props {
  slug: string;
  shots: ShotItem[];
  selectedId: string | null;
  animatic: { name: string; rel_path: string } | null;
  /** The shot order changed after this animatic was built: its timing no longer matches the cards. */
  stale?: boolean;
  onClearSelection: () => void;
  onReveal: (rel: string) => void;
}

/** Tolerance for treating an animatic as one segment per shot in shotlist order (skill `storyboard animatic`). */
const ALIGN_TOLERANCE = 0.03;
const DEFAULT_SHOT_S = 3;

/** Main viewer: the animatic, jumping to the clicked shot when the animatic is shot-aligned;
 *  otherwise the clicked shot itself (selected take, else keyframe). */
export function ShotViewer({ slug, shots, selectedId, animatic, stale = false, onClearSelection, onReveal }: Props) {
  const video = useRef<HTMLVideoElement | null>(null);
  const [duration, setDuration] = useState<number | null>(null);
  const [takes, setTakes] = useState<Record<string, string>>({});
  const stopAt = useRef<number | null>(null);

  useEffect(() => {
    apiFetch<DailiesData>(`/api/projects/${slug}/dailies`)
      .then((d) => {
        const map: Record<string, string> = {};
        for (const g of d.groups) {
          const pick = g.takes.find((t) => t.take === g.selected_take && t.mp4_rel) || null;
          if (pick?.mp4_rel) map[g.shot_id] = pick.mp4_rel;
        }
        setTakes(map);
      })
      .catch(() => setTakes({}));
  }, [slug]);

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
  const showAnimatic = Boolean(animatic) && (!selected || aligned);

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

  const title = showAnimatic
    ? `Animatik: ${animatic?.name}${selected && aligned ? ` · ${selected.id}` : ''}`
    : `${selected?.id} · ${takes[selected?.id || ''] ? 'secili take' : 'keyframe'}`;

  return (
    <div className="panel shot-viewer" style={{ marginBottom: 16 }}>
      <div className="panel-title">
        <span>{title}</span>
        <span className="actions-row">
          {selected && !aligned && animatic && (
            <button className="btn btn-sm" onClick={onClearSelection}>Animatige don</button>
          )}
          {showAnimatic && animatic && (
            <button className="btn btn-sm" onClick={() => onReveal(animatic.rel_path)}>Finder&apos;da goster</button>
          )}
        </span>
      </div>
      {showAnimatic && animatic ? (
        <>
          <video ref={video} controls preload="metadata" className="viewer-media" src={mediaUrl(slug, animatic.rel_path)}
            onLoadedMetadata={(e) => setDuration(e.currentTarget.duration)} onTimeUpdate={onTime}
            onPlay={() => { if (!selectedId) stopAt.current = null; }} />
          {animatic && duration !== null && !aligned && !stale && (
            <p className="hint">
              Bu animatik plan sirasiyla birebir ortusmuyor ({duration.toFixed(1)} sn, planlarin toplami {total.toFixed(1)} sn);
              bir karta tiklayinca o plan burada ayri gosterilir.
            </p>
          )}
        </>
      ) : selected && takes[selected.id] ? (
        <video key={takes[selected.id]} controls autoPlay preload="metadata" className="viewer-media"
          src={mediaUrl(slug, takes[selected.id])} />
      ) : selected?.keyframe ? (
        <img key={selected.keyframe} className="viewer-media" src={mediaUrl(slug, selected.keyframe)} alt={`${selected.id} keyframe`} />
      ) : (
        <p className="hint">Bu planin henuz keyframe'i ya da take'i yok.</p>
      )}
    </div>
  );
}

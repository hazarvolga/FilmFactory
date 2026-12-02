import { useEffect, useRef, useState } from 'react';

interface Props {
  slug: string;
  shotId: string;
  durationS?: number | null;
  fps?: number;
  revKey?: string | number;
}

/** `engine === 'kod'` planları için `sandbox="allow-scripts"` canlı HTML önizleme ve deterministik kare sürgüsü. */
export function KodCanliOnizleme({ slug, shotId, durationS, fps = 24, revKey }: Props) {
  const totalFrames = Math.max(2, Math.round(Math.max(0.5, Number(durationS) || 4) * fps));
  const [frame, setFrame] = useState(0);
  const [playing, setPlaying] = useState(false);
  const iframeRef = useRef<HTMLIFrameElement | null>(null);

  const sendSeek = (nextFrame: number) => {
    const clamped = Math.max(0, Math.min(totalFrames - 1, Math.round(nextFrame)));
    setFrame(clamped);
    iframeRef.current?.contentWindow?.postMessage({ type: 'seek', frame: clamped }, '*');
  };

  useEffect(() => {
    if (!playing) return;
    const ms = Math.max(16, Math.round(1000 / Math.max(12, fps)));
    const id = window.setInterval(() => {
      setFrame((prev) => {
        const next = (prev + 1) % totalFrames;
        iframeRef.current?.contentWindow?.postMessage({ type: 'seek', frame: next }, '*');
        return next;
      });
    }, ms);
    return () => window.clearInterval(id);
  }, [playing, fps, totalFrames]);

  const src = `/api/projects/${encodeURIComponent(slug)}/shots/${encodeURIComponent(shotId)}/kod-onizleme?fps=${fps}${revKey !== undefined ? `&v=${encodeURIComponent(String(revKey))}` : ''}`;

  return (
    <div data-yuvarlak-yok style={{ marginTop: 8, border: '1px solid var(--border-subtle, #2a3140)', borderRadius: 6, overflow: 'hidden' }}>
      <iframe
        ref={iframeRef}
        title={`${shotId} canlı kod önizleme`}
        src={src}
        sandbox="allow-scripts"
        onLoad={() => sendSeek(frame)}
        style={{ width: '100%', aspectRatio: '16 / 9', border: 0, display: 'block', background: '#0b0e14' }}
      />
      <div className="actions-row" style={{ gap: 8, padding: '6px 8px', alignItems: 'center' }}>
        <button type="button" className="btn btn-sm" onClick={() => setPlaying((p) => !p)}>
          {playing ? 'Duraklat' : 'Oynat'}
        </button>
        <input
          type="range"
          aria-label="Önizleme karesi"
          min={0}
          max={totalFrames - 1}
          value={Math.min(frame, totalFrames - 1)}
          onChange={(e) => { setPlaying(false); sendSeek(Number(e.target.value)); }}
          style={{ flex: 1 }}
        />
        <span className="hint" style={{ minWidth: 68, textAlign: 'right', fontVariantNumeric: 'tabular-nums' }}>
          {frame} / {totalFrames - 1}
        </span>
      </div>
    </div>
  );
}

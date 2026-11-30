import { useEffect, useRef, useState } from 'react';
import { apiFetch, mediaUrl } from '../api';
import type { DailiesData, DailiesTake, IntentOverview, IntentShot } from '../types';
import { Select } from './ui/Select';

interface Props {
  slug: string;
  shot: IntentShot;
  notify: (msg: string) => void;
  onChange: (overview: IntentOverview) => void;
}

/** Uncuttable shots: play a take, stop on the moment, mark that frame (`niyet an`). */
export function MomentMarker({ slug, shot, notify, onChange }: Props) {
  const [takes, setTakes] = useState<DailiesTake[]>([]);
  const [take, setTake] = useState<string>('');
  const [frame, setFrame] = useState(0);
  const video = useRef<HTMLVideoElement | null>(null);

  useEffect(() => {
    apiFetch<DailiesData>(`/api/projects/${slug}/dailies`)
      .then((d) => {
        const list = (d.groups.find((g) => g.shot_id === shot.id)?.takes || []).filter((t) => t.mp4_rel);
        setTakes(list);
        setTake((cur) => cur || shot.card?.an?.take || list[0]?.take || '');
      })
      .catch(() => setTakes([]));
  }, [slug, shot.id, shot.card?.an?.take]);

  const current = takes.find((t) => t.take === take);
  const fps = shot.fps || 24;

  const step = (n: number) => {
    const v = video.current;
    if (!v) return;
    v.pause();
    v.currentTime = Math.max(0, v.currentTime + n / fps);
  };

  const mark = async () => {
    try {
      const res = await apiFetch<{ intent: IntentOverview }>(`/api/projects/${slug}/shots/${shot.id}/intent/moment`, {
        method: 'POST', body: JSON.stringify({ take, kare: frame }),
      });
      onChange(res.intent);
      notify(`${shot.id}: asil an ${take} / kare ${frame} olarak isaretlendi.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'An isaretlenemedi');
    }
  };

  const an = shot.card?.an;
  return (
    <section className="panel" aria-label={`${shot.id} asil an`}>
      <div className="panel-title">
        <span>Asil an (kurgu kesmez)</span>
        <span className={`gate-badge ${an ? 'pass' : 'flag'}`}>{an ? `${an.take} · kare ${an.kare}` : 'Isaretlenmedi'}</span>
      </div>
      {takes.length === 0 ? (
        <p className="hint">Bu plan icin cekilmis take yok. Cekimden sonra burada anı secersiniz.</p>
      ) : (
        <>
          <Select className="input-field" value={take} onChange={(v) => setTake(v)} aria-label="Take">
            {takes.map((t) => <option key={t.take} value={t.take}>{t.take} · {t.katman} · {t.karar || 'karar yok'}</option>)}
          </Select>
          {current?.mp4_rel && (
            <video ref={video} key={current.mp4_rel} className="moment-video" controls preload="metadata"
              src={mediaUrl(slug, current.mp4_rel)}
              onTimeUpdate={(e) => setFrame(Math.round(e.currentTarget.currentTime * fps))}
              onSeeked={(e) => setFrame(Math.round(e.currentTarget.currentTime * fps))} />
          )}
          <div className="actions-row">
            <button className="btn btn-sm" onClick={() => step(-1)} aria-label="Bir kare geri">-1 kare</button>
            <span className="mono">kare {frame}</span>
            <button className="btn btn-sm" onClick={() => step(1)} aria-label="Bir kare ileri">+1 kare</button>
            <button className="btn btn-primary" disabled={!take} onClick={mark}>Bu kare asil an</button>
          </div>
        </>
      )}
    </section>
  );
}

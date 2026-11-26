import { useCallback, useEffect, useState } from 'react';
import { mediaUrl } from '../api';
import type { IntentOverview, IntentShot, ShotItem } from '../types';
import { EndFramePicker } from './EndFramePicker';
import { MomentMarker } from './MomentMarker';
import { NiyetPanel } from './NiyetPanel';

interface Props {
  slug: string;
  shot: ShotItem;
  intent: IntentShot | null;
  ratioClass: string;
  notify: (msg: string) => void;
  onIntent: (overview: IntentOverview) => void;
  reload: () => void;
  onClose: () => void;
  onJobStarted?: (jobId: string) => void;
}

/** Side panel for the shot the director clicked: large preview, intent card, end frame, moment. */
export function ShotDetail({ slug, shot, intent, ratioClass, notify, onIntent, reload, onClose, onJobStarted }: Props) {
  const [dirty, setDirty] = useState(false);
  const [asking, setAsking] = useState(false);
  const requestClose = useCallback(() => {
    if (dirty) setAsking(true);
    else onClose();
  }, [dirty, onClose]);

  useEffect(() => {
    setDirty(false);
    setAsking(false);
  }, [shot.id]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') requestClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [requestClose]);

  return (
    <aside className="shot-detail" aria-label={`${shot.id} ayrintisi`}>
      <div className="shot-detail-head">
        <div>
          <strong>{shot.id}</strong>
          <div className="hint">{shot.purpose || [shot.size, shot.angle, shot.move].filter(Boolean).join(' · ')}</div>
        </div>
        <button className="btn btn-ghost btn-sm" onClick={requestClose} aria-label="Paneli kapat">Kapat</button>
      </div>
      <p className="hint">Dugmeyle yaptiginiz her islem aninda kaydedilir; paneli kapatmak bir seyi silmez.</p>
      {asking && (
        <div className="banner-warn" role="alertdialog" aria-label="Gonderilmemis metin">
          <span>Yazdiginiz ama gondermediginiz metin var; kapatirsaniz kaybolur.</span>
          <span className="actions-row">
            <button className="btn btn-sm" onClick={() => setAsking(false)}>Geri don</button>
            <button className="btn btn-sm btn-danger" onClick={onClose}>Yine de kapat</button>
          </span>
        </div>
      )}

      <div className={`shot-frame-wrap ${ratioClass}`}>
        {shot.keyframe ? (
          <img key={shot.keyframe} src={mediaUrl(slug, shot.keyframe)} alt={`${shot.id} ilk kare`} />
        ) : (
          <div className="frame-empty">Keyframe bekleniyor</div>
        )}
      </div>
      {intent?.end_keyframe && (
        <div className={`shot-frame-wrap ${ratioClass}`} style={{ marginTop: 8 }}>
          <img key={intent.end_keyframe} src={mediaUrl(slug, intent.end_keyframe)} alt={`${shot.id} son kare`} />
          <div className="frame-overlay-top"><span className="frame-tag">son kare</span></div>
        </div>
      )}

      {intent ? (
        <>
          <NiyetPanel key={shot.id} slug={slug} shot={intent} notify={notify} onChange={onIntent} onDirty={setDirty} />
          {intent.two_frame && (
            <EndFramePicker slug={slug} shot={intent} notify={notify} onChange={onIntent} reload={reload}
              onJobStarted={onJobStarted} />
          )}
          {intent.card?.kesilemez && <MomentMarker slug={slug} shot={intent} notify={notify} onChange={onIntent} />}
        </>
      ) : (
        <p className="hint">Niyet bilgisi okunuyor...</p>
      )}
    </aside>
  );
}

import { useCallback, useEffect, useState } from 'react';
import { mediaUrl } from '../api';
import type { ContinuityOptions, IntentOverview, IntentShot, ShotItem, StoryboardData } from '../types';
import { ChainToggle } from './ChainToggle';
import { useLightbox } from './Lightbox';
import { ShotCameraControls } from './ShotCameraControls';
import { EndFramePicker } from './EndFramePicker';
import { MomentMarker } from './MomentMarker';
import { NiyetPanel } from './NiyetPanel';
import { ShotContinuityChips } from './actions/ShotContinuityChips';
import { ShotEngineControls } from './actions/ShotEngineControls';
import { KodCanliOnizleme } from './actions/KodCanliOnizleme';
import { BlenderKeyframesButton } from './actions/BlenderKeyframesButton';
import { BlenderShootButton } from './actions/BlenderShootButton';
import { BlenderSceneButton } from './actions/BlenderSceneButton';

interface Props {
  slug: string;
  shot: ShotItem;
  intent: IntentShot | null;
  continuityOptions?: ContinuityOptions;
  ratioClass: string;
  inline?: boolean;
  notify: (msg: string) => void;
  onIntent: (overview: IntentOverview) => void;
  onStoryboard?: (storyboard: StoryboardData) => void;
  reload: () => void;
  onClose: () => void;
  onJobStarted?: (jobId: string) => void;
}

/** Detail panel for the shot the director clicked: inline below ShotViewer (or side drawer when inline=false). */
export function ShotDetail({
  slug,
  shot,
  intent,
  continuityOptions,
  ratioClass,
  inline = false,
  notify,
  onIntent,
  onStoryboard,
  reload,
  onClose,
  onJobStarted,
}: Props) {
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

  const lb = useLightbox();
  const frames = [
    ...(shot.keyframe ? [{ src: mediaUrl(slug, shot.keyframe), caption: 'ilk kare' }] : []),
    ...(intent?.end_keyframe ? [{ src: mediaUrl(slug, intent.end_keyframe), caption: 'son kare' }] : []),
  ];

  if (inline) {
    return (
      <section className="panel shot-detail-inline" aria-label={`${shot.id} ayrintisi`}>
        <div className="shot-detail-inline-head">
          <div style={{ minWidth: 0 }}>
            <strong>{shot.id} · Plan Ayrıntıları</strong>
            <span className="hint" style={{ marginLeft: 10 }}>
              {shot.purpose || [shot.size, shot.angle, shot.move].filter(Boolean).join(' · ')}
            </span>
          </div>
          <button className="btn btn-ghost btn-sm" onClick={requestClose} aria-label="Paneli kapat">Kapat</button>
        </div>
        {asking && (
          <div className="banner-warn" role="alertdialog" aria-label="Gonderilmemis metin" style={{ marginBottom: 10 }}>
            <span>Yazdığınız ama göndermediğiniz metin var; kapatırsanız kaybolur.</span>
            <span className="actions-row">
              <button className="btn btn-sm" onClick={() => setAsking(false)}>Geri dön</button>
              <button className="btn btn-sm btn-danger" onClick={onClose}>Yine de kapat</button>
            </span>
          </div>
        )}
        <div className="shot-detail-inline-grid">
          <div className="shot-detail-col">
            {intent ? (
              <NiyetPanel key={shot.id} slug={slug} shot={intent} notify={notify} onChange={onIntent} onDirty={setDirty} />
            ) : (
              <p className="hint">Niyet bilgisi okunuyor...</p>
            )}
            <div className="shot-detail-section">
              <div className="sidebar-label">Süreklilik Referansları (Karakter / Mekân / Nesne)</div>
              <ShotContinuityChips
                slug={slug}
                shot={shot}
                options={continuityOptions}
                showEmptyHint
                notify={notify}
                onUpdated={(sb) => onStoryboard?.(sb)}
              />
            </div>
          </div>

          <div className="shot-detail-col">
            <div className="shot-detail-section" style={{ marginTop: 0, paddingTop: 0, borderTop: 'none' }}>
              <div className="sidebar-label">Üretim Motoru</div>
              <ShotEngineControls
                slug={slug}
                shotId={shot.id}
                engine={shot.engine}
                kodSablon={shot.kod_sablon}
                kodSablonOtomatik={shot.kod_sablon_otomatik}
                mimari={shot.mimari}
                sahne3d={shot.sahne3d}
                durationS={shot.duration_s}
                yazi={shot.yazi}
                showTemplateSelect
                notify={notify}
                onUpdated={(sb) => onStoryboard?.(sb)}
                onJobStarted={onJobStarted}
              />
              {shot.engine === 'blender' && (
                <BlenderShootButton slug={slug} shotId={shot.id} notify={notify} reload={reload} onJobStarted={onJobStarted} />
              )}
            </div>
            {intent && (
              <>
                <ShotCameraControls slug={slug} shot={shot} notify={notify} onSaved={reload} />
                <BlenderSceneButton slug={slug} shotId={shot.id} notify={notify} shot={shot} reload={reload} />
                <BlenderKeyframesButton slug={slug} shotId={shot.id} notify={notify} reload={reload} onJobStarted={onJobStarted} glbVar={shot.blender_plan?.kare_uygun} sahneDurumu={shot.blender_plan?.durum} />
                {intent.two_frame && (
                  <EndFramePicker slug={slug} shot={intent} notify={notify} onChange={onIntent} reload={reload}
                    onJobStarted={onJobStarted} />
                )}
                <ChainToggle slug={slug} shot={intent} notify={notify} onChange={onIntent} />
                {intent.card?.kesilemez && <MomentMarker slug={slug} shot={intent} notify={notify} onChange={onIntent} />}
              </>
            )}
          </div>
        </div>
      </section>
    );
  }

  return (
    <aside className="shot-detail" aria-label={`${shot.id} ayrintisi`}>
      {lb.node}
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
        {shot.engine === 'kod' && shot.latest_kod_mp4 ? (
          <video
            key={shot.latest_kod_mp4}
            src={mediaUrl(slug, shot.latest_kod_mp4)}
            controls
            muted
            playsInline
            preload="metadata"
            style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }}
          />
        ) : shot.keyframe ? (
          <>
            <img key={shot.keyframe} src={mediaUrl(slug, shot.keyframe)} alt={`${shot.id} ilk kare`} className="zoom-img"
              onClick={() => lb.open(frames, 0, shot.id)} />
            <button type="button" className="zoom-btn" onClick={() => lb.open(frames, 0, shot.id)}
              aria-label={`${shot.id} ilk karesini büyük pencerede aç`}>⤢ Büyüt</button>
          </>
        ) : shot.latest_kod_mp4 ? (
          <video
            key={shot.latest_kod_mp4}
            src={mediaUrl(slug, shot.latest_kod_mp4)}
            controls
            muted
            playsInline
            preload="metadata"
            style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }}
          />
        ) : (
          <div className="frame-empty">{shot.engine === 'kod' ? 'Kodla üretilmeyi bekliyor' : 'Keyframe bekleniyor'}</div>
        )}
      </div>
      {intent?.end_keyframe && (
        <div className={`shot-frame-wrap ${ratioClass}`} style={{ marginTop: 8 }}>
          <img key={intent.end_keyframe} src={mediaUrl(slug, intent.end_keyframe)} alt={`${shot.id} son kare`} className="zoom-img"
            onClick={() => lb.open(frames, Math.max(frames.length - 1, 0), shot.id)} />
          <button type="button" className="zoom-btn" onClick={() => lb.open(frames, Math.max(frames.length - 1, 0), shot.id)}
            aria-label={`${shot.id} son karesini büyük pencerede aç`}>⤢ Büyüt</button>
          <div className="frame-overlay-top"><span className="frame-tag">son kare</span></div>
        </div>
      )}

      <div className="shot-detail-section">
        <div className="sidebar-label">Üretim Motoru</div>
        <ShotEngineControls
          slug={slug}
          shotId={shot.id}
          engine={shot.engine}
          kodSablon={shot.kod_sablon}
          kodSablonOtomatik={shot.kod_sablon_otomatik}
          mimari={shot.mimari}
          sahne3d={shot.sahne3d}
          durationS={shot.duration_s}
          yazi={shot.yazi}
          showTemplateSelect
          notify={notify}
          onUpdated={(sb) => onStoryboard?.(sb)}
          onJobStarted={onJobStarted}
        />
        {shot.engine === 'kod' && (
          shot.kod_sablon === 'sahne3d' || shot.kod_sablon === 'mimari' ? (
            <p className="hint" style={{ marginTop: 6 }}>
              3B WebGL2 şablonları ({shot.kod_sablon}) yerel modül güvenliği nedeniyle canlı iframe yerine <strong>Kodla üret</strong> ile render edilir.
            </p>
          ) : (
            <KodCanliOnizleme
              slug={slug}
              shotId={shot.id}
              durationS={shot.duration_s}
              revKey={`${shot.kod_sablon ?? ''}-${shot.duration_s ?? ''}`}
            />
          )
        )}
        {shot.engine === 'blender' && (
          <BlenderShootButton slug={slug} shotId={shot.id} notify={notify} reload={reload} onJobStarted={onJobStarted} />
        )}
      </div>

      <div className="shot-detail-section">
        <div className="sidebar-label">Süreklilik Referansları (Mekân / Nesne)</div>
        <ShotContinuityChips
          slug={slug}
          shot={shot}
          options={continuityOptions}
          showEmptyHint
          notify={notify}
          onUpdated={(sb) => onStoryboard?.(sb)}
        />
      </div>

      {intent ? (
        <>
          <NiyetPanel key={shot.id} slug={slug} shot={intent} notify={notify} onChange={onIntent} onDirty={setDirty} />
          <ChainToggle slug={slug} shot={intent} notify={notify} onChange={onIntent} />
          <ShotCameraControls slug={slug} shot={shot} notify={notify} onSaved={reload} />
          <BlenderSceneButton slug={slug} shotId={shot.id} notify={notify} shot={shot} reload={reload} />
          <BlenderKeyframesButton slug={slug} shotId={shot.id} notify={notify} reload={reload} onJobStarted={onJobStarted} glbVar={shot.blender_plan?.kare_uygun} sahneDurumu={shot.blender_plan?.durum} />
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

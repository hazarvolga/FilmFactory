import { useEffect, useState } from 'react';
import { apiFetch, subscribeJobLogs } from '../../api';
import type { MimariParams, StoryboardData } from '../../types';
import { MimariParamsForm } from './MimariParamsForm';

export type KodSablon = 'pafta' | 'baslik' | 'veri' | 'jenerik' | 'mimari' | 'sahne3d';
type KodSeviye = '1080p' | '1440p' | '4k';

interface Props {
  slug: string;
  shotId: string;
  engine: string;
  kodSablon?: KodSablon;
  mimari?: MimariParams;
  compact?: boolean;
  showTemplateSelect?: boolean;
  notify: (msg: string) => void;
  onUpdated: (storyboard: StoryboardData) => void;
  onJobStarted?: (jobId: string) => void;
}

const SABLONLAR: { id: KodSablon; label: string }[] = [
  { id: 'pafta', label: 'Pafta' },
  { id: 'baslik', label: 'Başlık' },
  { id: 'veri', label: 'Veri' },
  { id: 'jenerik', label: 'Jenerik' },
  { id: 'mimari', label: 'Mimari (3B · düz çizgi)' },
  { id: 'sahne3d', label: '3B Sahne (.glb · Three.js)' },
];

const SEVIYELER: KodSeviye[] = ['1080p', '1440p', '4k'];

/** Per-shot engine selector (`AI ile üret` vs `Kodla üret`) + CPU HTML Canvas render trigger. */
export function ShotEngineControls({
  slug,
  shotId,
  engine,
  kodSablon,
  mimari,
  compact = false,
  showTemplateSelect = false,
  notify,
  onUpdated,
  onJobStarted,
}: Props) {
  const [saving, setSaving] = useState(false);
  const [rendering, setRendering] = useState(false);
  const [sablon, setSablon] = useState<KodSablon>(kodSablon || 'pafta');
  const [seviye, setSeviye] = useState<KodSeviye>('1080p');
  const isMimari = sablon === 'mimari';
  const isSahne3d = sablon === 'sahne3d';
  const isThree = isMimari || isSahne3d;
  const isKod = engine === 'kod';

  useEffect(() => {
    if (kodSablon) setSablon(kodSablon);
  }, [kodSablon]);

  const changeSablon = async (next: KodSablon) => {
    setSablon(next);
    try {
      const res = await apiFetch<{ storyboard: StoryboardData }>(
        `/api/projects/${slug}/shots/${shotId}/meta`,
        {
          method: 'PATCH',
          body: JSON.stringify({ kod_sablon: next }),
        },
      );
      onUpdated(res.storyboard);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kod şablonu kaydedilemedi');
    }
  };

  const switchEngine = async (next: 'h3' | 'kod') => {
    if ((next === 'kod') === isKod || saving) return;
    setSaving(true);
    try {
      const res = await apiFetch<{ storyboard: StoryboardData }>(
        `/api/projects/${slug}/shots/${shotId}/meta`,
        {
          method: 'PATCH',
          body: JSON.stringify({ engine: next }),
        },
      );
      onUpdated(res.storyboard);
      notify(`${shotId} motoru: ${next === 'kod' ? 'Kodla üret (CPU Canvas)' : 'AI ile üret (MiniMax H3)'}.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Motor guncellenemedi');
    } finally {
      setSaving(false);
    }
  };

  const triggerKodRender = async () => {
    if (rendering) return;
    setRendering(true);
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/kod/render`, {
        method: 'POST',
        body: JSON.stringify({
          plan: shotId,
          sablon: showTemplateSelect ? sablon : undefined,
          seviye: isThree ? seviye : undefined,
          dry_run: false,
        }),
      });
      onJobStarted?.(res.job_id);
      notify(isSahne3d
        ? `${shotId} 3B Sahne (.glb · Three.js · ${seviye}) render ediliyor...`
        : isMimari
          ? `${shotId} mimari 3B render (three.js · ${seviye})...`
          : `${shotId} kodla uretiliyor (CPU / HTML Canvas · 1080p)...`);
      subscribeJobLogs(res.job_id, (ev) => {
        if (ev.type === 'done' || ev.type === 'error') {
          setRendering(false);
          notify(ev.type === 'done' ? `${shotId} kodla uretim tamamlandi.` : `${shotId} kodla uretim hata verdi.`);
        }
      });
    } catch (err: unknown) {
      setRendering(false);
      notify(err instanceof Error ? err.message : 'Kodla uretim baslatilamadi');
    }
  };

  return (
    <div className={`engine-bar ${compact ? 'compact' : ''}`}>
      <div className="engine-seg" role="group" aria-label={`${shotId} uretim motoru`}>
        <button
          type="button"
          className={`engine-btn ${!isKod ? 'on' : ''}`}
          disabled={saving}
          aria-pressed={!isKod}
          onClick={() => switchEngine('h3')}
        >
          AI ile üret
        </button>
        <button
          type="button"
          className={`engine-btn ${isKod ? 'on kod' : ''}`}
          disabled={saving}
          aria-pressed={isKod}
          onClick={() => switchEngine('kod')}
        >
          Kodla üret
        </button>
      </div>

      {isKod && (
        <div className="kod-action-row">
          {showTemplateSelect && (
            <select
              className="shot-file-select mono"
              aria-label={`${shotId} kod şablonu`}
              value={sablon}
              onChange={(e) => changeSablon(e.target.value as KodSablon)}
            >
              {SABLONLAR.map((s) => (
                <option key={s.id} value={s.id}>{s.label}</option>
              ))}
            </select>
          )}
          {showTemplateSelect && isThree && (
            <select
              className="shot-file-select mono"
              aria-label={`${shotId} render kalitesi`}
              value={seviye}
              onChange={(e) => setSeviye(e.target.value as KodSeviye)}
            >
              {SEVIYELER.map((sv) => <option key={sv} value={sv}>{sv === '4k' ? '4K' : sv}</option>)}
            </select>
          )}
          <button
            type="button"
            className="btn btn-sm btn-kod"
            disabled={rendering}
            onClick={triggerKodRender}
          >
            {rendering ? 'Üretiliyor...' : 'Kodla üret'}
          </button>
          {isSahne3d ? (
            <span className="kod-badge" title="Projedeki .glb 3B modelleri GLTFLoader ve AnimationMixer ile render edilir">
              three.js 3B · .glb sahne · {seviye === '4k' ? '4K' : seviye}
            </span>
          ) : isMimari ? (
            <span className="kod-badge" title="three.js WebGL ile gerçek 3B geometri: çizgiler kareden kareye kaymaz">
              three.js 3B · düz çizgi · {seviye === '4k' ? '4K' : seviye}
            </span>
          ) : (
            <span className="kod-badge" title="HTML Canvas 2D ile CPU üzerinden render edilir">
              CPU / HTML Canvas · GPU kullanmaz · 1080p
            </span>
          )}
        </div>
      )}
      {isKod && isMimari && !compact && (
        <MimariParamsForm slug={slug} shotId={shotId} value={mimari} notify={notify} onUpdated={onUpdated} />
      )}
    </div>
  );
}

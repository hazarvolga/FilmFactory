import { useEffect, useState } from 'react';
import { apiFetch, subscribeJobLogs } from '../../api';
import type { StoryboardData } from '../../types';

export type KodSablon = 'pafta' | 'baslik' | 'veri' | 'jenerik';

interface Props {
  slug: string;
  shotId: string;
  engine: string;
  kodSablon?: KodSablon;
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
];

/** Per-shot engine selector (`AI ile üret` vs `Kodla üret`) + CPU HTML Canvas render trigger. */
export function ShotEngineControls({
  slug,
  shotId,
  engine,
  kodSablon,
  compact = false,
  showTemplateSelect = false,
  notify,
  onUpdated,
  onJobStarted,
}: Props) {
  const [saving, setSaving] = useState(false);
  const [rendering, setRendering] = useState(false);
  const [sablon, setSablon] = useState<KodSablon>(kodSablon || 'pafta');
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
          dry_run: false,
        }),
      });
      onJobStarted?.(res.job_id);
      notify(`${shotId} kodla uretiliyor (CPU / HTML Canvas · 1080p)...`);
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
          <button
            type="button"
            className="btn btn-sm btn-kod"
            disabled={rendering}
            onClick={triggerKodRender}
          >
            {rendering ? 'Üretiliyor...' : 'Kodla üret'}
          </button>
          <span className="kod-badge" title="HTML Canvas 2D ile CPU üzerinden render edilir">
            CPU / HTML Canvas · GPU kullanmaz · 1080p
          </span>
        </div>
      )}
    </div>
  );
}

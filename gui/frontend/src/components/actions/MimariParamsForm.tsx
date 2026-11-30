import { useEffect, useState } from 'react';
import { apiFetch } from '../../api';
import type { MimariParams, StoryboardData } from '../../types';
import { Select } from '../ui/Select';

interface Props {
  slug: string;
  shotId: string;
  value?: MimariParams;
  notify: (msg: string) => void;
  onUpdated: (storyboard: StoryboardData) => void;
}

const PLANLAR: { id: NonNullable<MimariParams['plan']>; label: string }[] = [
  { id: 'kare', label: 'Kare' },
  { id: 'dikdortgen', label: 'Dikdörtgen' },
  { id: 'L', label: 'L plan' },
];

const HAREKETLER: { id: NonNullable<MimariParams['hareket']>; label: string }[] = [
  { id: 'crane', label: 'Yükselen (crane)' },
  { id: 'orbit', label: 'Dönen (orbit)' },
  { id: 'dolly', label: 'Yaklaşan (dolly)' },
  { id: 'sabit', label: 'Sabit' },
];

const KAT_MIN = 3;
const KAT_MAX = 120;
const KAT_VARSAYILAN = 32;

/** kod 'mimari' (three.js) plan parametreleri: kat, plan biçimi, kamera hareketi, paftadan render geçişi. */
export function MimariParamsForm({ slug, shotId, value, notify, onUpdated }: Props) {
  const [params, setParams] = useState<MimariParams>(value || {});
  const [katText, setKatText] = useState(String(value?.kat ?? KAT_VARSAYILAN));

  useEffect(() => {
    setParams(value || {});
    setKatText(String(value?.kat ?? KAT_VARSAYILAN));
  }, [value]);

  const save = async (next: MimariParams) => {
    setParams(next);
    try {
      const res = await apiFetch<{ storyboard: StoryboardData }>(`/api/projects/${slug}/shots/${shotId}/meta`, {
        method: 'PATCH',
        body: JSON.stringify({ mimari: next }),
      });
      onUpdated(res.storyboard);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Mimari parametreler kaydedilemedi');
    }
  };

  const commitKat = () => {
    const n = Math.round(Number(katText));
    if (!Number.isFinite(n) || n < KAT_MIN || n > KAT_MAX) {
      notify(`Kat sayısı ${KAT_MIN}-${KAT_MAX} arasında olmalı.`);
      setKatText(String(params.kat ?? KAT_VARSAYILAN));
      return;
    }
    if (n !== params.kat) save({ ...params, kat: n });
  };

  return (
    <div className="mimari-form" role="group" aria-label={`${shotId} mimari parametreleri`}>
      <label className="mimari-field">
        <span>Kat</span>
        <input
          className="shot-file-select mono"
          type="number"
          min={KAT_MIN}
          max={KAT_MAX}
          value={katText}
          onChange={(e) => setKatText(e.target.value)}
          onBlur={commitKat}
          onKeyDown={(e) => e.key === 'Enter' && commitKat()}
        />
      </label>
      <label className="mimari-field">
        <span>Plan</span>
        <Select
          className="shot-file-select"
          value={params.plan || 'kare'}
          onChange={(v) => save({ ...params, plan: v as MimariParams['plan'] })}
        >
          {PLANLAR.map((p) => <option key={p.id} value={p.id}>{p.label}</option>)}
        </Select>
      </label>
      <label className="mimari-field">
        <span>Kamera</span>
        <Select
          className="shot-file-select"
          value={params.hareket || 'crane'}
          onChange={(v) => save({ ...params, hareket: v as MimariParams['hareket'] })}
        >
          {HAREKETLER.map((h) => <option key={h.id} value={h.id}>{h.label}</option>)}
        </Select>
      </label>
      <label className="mimari-field mimari-check">
        <input
          type="checkbox"
          checked={params.gecis ?? true}
          onChange={(e) => save({ ...params, gecis: e.target.checked })}
        />
        <span>Paftadan render'a geçiş</span>
      </label>
    </div>
  );
}

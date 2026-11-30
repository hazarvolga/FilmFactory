import { useEffect, useState } from 'react';
import { apiFetch } from '../api';
import type { ShotItem } from '../types';
import { Select } from './ui/Select';

interface Props {
  slug: string;
  shot: ShotItem;
  notify: (msg: string) => void;
  onSaved: () => void;
}

const SECENEK = {
  size: ['Extreme wide shot', 'Wide shot', 'Medium shot', 'Medium close-up', 'Close-up', 'Close-up detail shot', 'Extreme close-up'],
  angle: ['eye level', 'low angle', 'low angle three-quarter side view', 'dramatic low angle', 'high angle', 'high angle establishing view', 'rear three-quarter high angle', "bird's-eye view", 'water level'],
  move: ['locked-off static frame', 'static', 'slow push-in', 'slow dolly out', 'subtle handheld drift', 'tracking shot, truck alongside the subject', 'slow tracking alongside', 'slow crane up', 'slow pan'],
};
const ETIKET = { size: 'Ölçek', angle: 'Açı', move: 'Kamera Hareketi' } as const;
type Alan = keyof typeof SECENEK;

/** Shot size, angle and camera move (English prompt fields). Real Select dropdowns so all presets stay visible. */
export function ShotCameraControls({ slug, shot, notify, onSaved }: Props) {
  const [deger, setDeger] = useState({ size: shot.size || '', angle: shot.angle || '', move: shot.move || '' });
  const [busy, setBusy] = useState(false);
  useEffect(() => setDeger({ size: shot.size || '', angle: shot.angle || '', move: shot.move || '' }), [shot.id, shot.size, shot.angle, shot.move]);
  const degisti = deger.size !== (shot.size || '') || deger.angle !== (shot.angle || '') || deger.move !== (shot.move || '');

  const kaydet = async () => {
    setBusy(true);
    try {
      await apiFetch(`/api/projects/${slug}/shots/${shot.id}/meta`, { method: 'PATCH', body: JSON.stringify(deger) });
      notify(`${shot.id}: kamera bilgisi kaydedildi. Kareyi veya videoyu yeniden üretince yeni kadraj kullanılır.`);
      onSaved();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kamera bilgisi kaydedilemedi');
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel" aria-label={`${shot.id} kamera`}>
      <div className="panel-title">
        <span>Kamera</span>
        <button className="btn btn-sm btn-primary" disabled={!degisti || busy} onClick={kaydet}>
          {busy ? 'Kaydediliyor...' : 'Kaydet'}
        </button>
      </div>
      <div className="camera-select-grid">
        {(Object.keys(SECENEK) as Alan[]).map((k) => {
          const cur = deger[k];
          const opts = cur && !SECENEK[k].includes(cur) ? [cur, ...SECENEK[k]] : SECENEK[k];
          return (
            <div key={k} className="brief-field">
              <label htmlFor={`kam-${shot.id}-${k}`}>{ETIKET[k]}</label>
              <Select
                id={`kam-${shot.id}-${k}`}
                className="input-field"
                value={cur}
                onChange={(v) => setDeger({ ...deger, [k]: v })}
              >
                <option value="">Seçiniz...</option>
                {opts.map((o) => <option key={o} value={o}>{o}</option>)}
              </Select>
            </div>
          );
        })}
      </div>
      {!shot.size && !shot.move && <p className="hint warn-text" style={{ marginTop: 6 }}>Ölçek ve hareket boş: kare ve video tek tip önden kadraj olur.</p>}
      <p className="hint" style={{ marginTop: 6 }}>
        Video prompt&apos;una gider; <code>.blend</code> sahnesi kullanılıyorsa Blender kamera yönüyle uyumlu tutun.
      </p>
    </section>
  );
}

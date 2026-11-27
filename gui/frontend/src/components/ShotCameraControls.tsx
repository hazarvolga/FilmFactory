import { useEffect, useState } from 'react';
import { apiFetch } from '../api';
import type { ShotItem } from '../types';

interface Props {
  slug: string;
  shot: ShotItem;
  notify: (msg: string) => void;
  onSaved: () => void;
}

const SECENEK = {
  size: ['Extreme wide shot', 'Wide shot', 'Medium shot', 'Medium close-up', 'Close-up', 'Extreme close-up'],
  angle: ['eye level', 'low angle', 'high angle', "bird's-eye view", 'water level'],
  move: ['static', 'slow push-in', 'slow dolly out', 'subtle handheld drift', 'slow tracking alongside', 'slow crane up', 'slow pan'],
};
const ETIKET = { size: 'Olcek', angle: 'Aci', move: 'Kamera hareketi' } as const;
type Alan = keyof typeof SECENEK;

/** Shot size, angle and camera move (English prompt fields). Empty fields gave identical frontal frames. */
export function ShotCameraControls({ slug, shot, notify, onSaved }: Props) {
  const [deger, setDeger] = useState({ size: shot.size || '', angle: shot.angle || '', move: shot.move || '' });
  const [busy, setBusy] = useState(false);
  useEffect(() => setDeger({ size: shot.size || '', angle: shot.angle || '', move: shot.move || '' }), [shot.id, shot.size, shot.angle, shot.move]);
  const degisti = deger.size !== (shot.size || '') || deger.angle !== (shot.angle || '') || deger.move !== (shot.move || '');

  const kaydet = async () => {
    setBusy(true);
    try {
      await apiFetch(`/api/projects/${slug}/shots/${shot.id}/meta`, { method: 'PATCH', body: JSON.stringify(deger) });
      notify(`${shot.id}: kamera bilgisi kaydedildi. Kareyi yeniden uretince yeni kadraj kullanilir.`);
      onSaved();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kamera bilgisi kaydedilemedi');
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel" aria-label={`${shot.id} kamera`}>
      <div className="panel-title"><span>Kamera</span></div>
      <div className="brief-grid">
        {(Object.keys(SECENEK) as Alan[]).map((k) => (
          <div key={k} className="brief-field">
            <label htmlFor={`kam-${shot.id}-${k}`}>{ETIKET[k]}</label>
            <input id={`kam-${shot.id}-${k}`} className="input-field" list={`kam-${k}-ops`} value={deger[k]}
              placeholder={SECENEK[k][1]} onChange={(e) => setDeger({ ...deger, [k]: e.target.value })} />
            <datalist id={`kam-${k}-ops`}>{SECENEK[k].map((o) => <option key={o} value={o} />)}</datalist>
          </div>
        ))}
      </div>
      {!shot.size && !shot.move && <p className="hint warn-text">Olcek ve hareket bos: kare ve video tek tip onden kadraj olur.</p>}
      <div className="actions-row" style={{ marginTop: 8 }}>
        <button className="btn btn-sm btn-primary" disabled={!degisti || busy} onClick={kaydet}>{busy ? 'Kaydediliyor...' : 'Kaydet'}</button>
      </div>
    </section>
  );
}

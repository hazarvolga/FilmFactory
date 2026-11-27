import { useState } from 'react';
import { apiFetch } from '../api';
import type { IntentOverview, IntentShot } from '../types';

interface Props {
  slug: string;
  shot: IntentShot;
  notify: (msg: string) => void;
  onChange: (overview: IntentOverview) => void;
}

/** "Onceki planin devami": the shot starts from the previous shot's last frame, so the camera does not jump. */
export function ChainToggle({ slug, shot, notify, onChange }: Props) {
  const [busy, setBusy] = useState(false);
  if (!shot.prev_id) return null;
  const on = shot.chain_from === shot.prev_id;

  const toggle = async () => {
    setBusy(true);
    try {
      onChange(await apiFetch<IntentOverview>(`/api/projects/${slug}/shots/${shot.id}/chain`, {
        method: 'PATCH', body: JSON.stringify({ chain_from: on ? null : shot.prev_id }),
      }));
      notify(on ? `${shot.id}: zincir kapatildi.` : `${shot.id}: ${shot.prev_id} planinin devami olarak cekilecek.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Zincir ayarlanamadi');
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel" aria-label={`${shot.id} zincir`}>
      <label className="chain-row">
        <input type="checkbox" checked={on} disabled={busy} onChange={toggle} />
        <span><strong>Onceki planin devami</strong> ({shot.prev_id})</span>
      </label>
      <p className="hint">
        Acikken bu plan, {shot.prev_id} planinin secili take'inin son karesinden baslar; kamera plan gecisinde atlamaz.
        Cekim sirasinda once {shot.prev_id} cekilip take'i secilmis olmali.
        {shot.chain_from && shot.chain_from !== shot.prev_id && ` Su an ${shot.chain_from} planina bagli.`}
      </p>
    </section>
  );
}

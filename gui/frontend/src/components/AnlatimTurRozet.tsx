import { useState } from 'react';
import { apiFetch } from '../api';
import { TUR_AD, turAciklamasi, turRozetMetni, type AnlatimTur, type AnlatimTurAd } from '../lib/story';
import { Select } from './ui/Select';

interface Props {
  slug: string;
  /** GET /story içindeki `anlatim_tur`; eski sunucuda yok. */
  tur?: AnlatimTur | null;
  /** Elle seçimden sonra sunucunun yeni değeri. */
  onTur: (t: AnlatimTur) => void;
  notify: (msg: string) => void;
}

/** Anlatım türü rozeti + değiştirme seçicisi + türe göre ne olacağını söyleyen cümle. */
export function AnlatimTurRozet({ slug, tur, onTur, notify }: Props) {
  const [busy, setBusy] = useState(false);
  const rozet = turRozetMetni(tur);
  const change = async (yeni: AnlatimTurAd) => {
    if (!tur || yeni === tur.tur) return;
    setBusy(true);
    try {
      const r = await apiFetch<{ anlatim_tur: AnlatimTur }>(`/api/projects/${slug}/story/anlatim-tur`, { method: 'POST', body: JSON.stringify({ tur: yeni }) });
      onTur(r.anlatim_tur);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Anlatım türü değiştirilemedi');
    } finally { setBusy(false); }
  };
  return (
    <div className="anlatim-tur">
      <div className="actions-row" style={{ gap: 8, alignItems: 'center' }}>
        {rozet && <span className="cast-chip st-pending" data-testid="anlatim-tur-rozet">{rozet}</span>}
        {tur && (
          <label className="hint" style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}>
            Tür
            <Select className="input-field" aria-label="Anlatım türü" value={tur.tur} disabled={busy} onChange={(v) => { void change(v as AnlatimTurAd); }}>
              {(Object.keys(TUR_AD) as AnlatimTurAd[]).map((k) => <option key={k} value={k}>{TUR_AD[k]}</option>)}
            </Select>
          </label>
        )}
      </div>
      <p className="hint" data-testid="anlatim-tur-aciklama">{turAciklamasi(tur?.tur)}</p>
    </div>
  );
}

import { useState } from 'react';
import { apiFetch } from '../../api';
import { KARAKTER_TURLERI, TUR_ETIKET } from '../../lib/cast';
import { Select } from '../ui/Select';

interface Props {
  slug: string;
  id: string;
  /** Sunucunun etkin türü (açık değilse tariften çıkarılmış). */
  tur: string;
  acik: boolean;
  disabled: boolean;
  notify: (msg: string) => void;
  onChanged: () => Promise<void>;
}

/** Karakter türü: referans kartı istemi, negatif liste ve anatomi kuralı buna göre seçilir (hayvan insana çizilmesin). */
export function CharacterKind({ slug, id, tur, acik, disabled, notify, onChanged }: Props) {
  const [work, setWork] = useState(false);
  const degistir = async (yeni: string) => {
    setWork(true);
    try {
      await apiFetch(`/api/projects/${slug}/cast/characters/${id}/kind`, { method: 'PUT', body: JSON.stringify({ tur: yeni }) });
      notify(`Karakter türü: ${TUR_ETIKET[yeni]}. Yeni bir aday üretin.`);
      await onChanged();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Tür kaydedilemedi');
    } finally {
      setWork(false);
    }
  };
  return (
    <div className="drawer-row">
      <label htmlFor="cast-kind">Karakter türü</label>
      <Select id="cast-kind" className="input-field" value={tur} disabled={disabled || work} onChange={(v) => degistir(v)}>
        {KARAKTER_TURLERI.map((t) => <option key={t} value={t}>{TUR_ETIKET[t]}</option>)}
      </Select>
      <span className="hint">{acik ? 'Yönetmen kararı.' : 'Tariften çıkarıldı; yanlışsa değiştirin.'} Hayvan ve yaratık kartları insan gibi giyinik çizilmez.</span>
    </div>
  );
}

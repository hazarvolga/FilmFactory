import { useEffect, useState } from 'react';
import { apiFetch } from '../../api';
import {
  briefDegeri, SOSYAL_MEDYA, TUR_SECENEKLERI, YAYIN_HEDEFLERI, profilSec, setBriefLine, turSecimi, type TurAd,
} from '../../lib/briefTemel';
import type { SosyalProfil } from '../../lib/story';
import { SosyalOlculer } from './SosyalOlculer';
import { Select } from '../ui/Select';

interface Props {
  briefMd: string;
  onChange: (md: string) => void;
  /** GET /story `sosyal_profil` (kayıtlı filme göre); yayın hedefi aynıysa kayıt durumunu da taşır. */
  sosyalProfil?: SosyalProfil | null;
  /** Son brief kaydından gelen tek satırlık otomatik uygulama durumu. */
  sosyalDurum?: string;
  sosyalDurumUyari?: boolean;
}

/** Tür çipleri (+ yalnız "Sosyal medya" için Yayın hedefi ve otomatik ölçü kartı). Tür satırı, yönetmen bir şey seçene kadar brief'e yazılmaz. */
export function TurSecici({ briefMd, onChange, sosyalProfil = null, sosyalDurum = '', sosyalDurumUyari = false }: Props) {
  const secili = turSecimi(briefMd);
  const kayitliTur = briefDegeri(briefMd, 'tur').trim();
  const hedef = briefDegeri(briefMd, 'yayin').trim();
  const [profiller, setProfiller] = useState<SosyalProfil[] | null>(null);
  const sosyal = secili === SOSYAL_MEDYA;

  // Kayıttan önce de ölçüler görünsün: tablo bir kez okunur, yayın hedefine göre seçilir.
  useEffect(() => {
    if (!sosyal || profiller !== null) return;
    let iptal = false;
    apiFetch<{ profiller?: SosyalProfil[] }>('/api/sosyal/profiller')
      .then((r) => { if (!iptal) setProfiller(r.profiller ?? []); })
      .catch(() => { if (!iptal) setProfiller([]); });
    return () => { iptal = true; };
  }, [sosyal, profiller]);

  const pickTur = (t: TurAd) => onChange(setBriefLine(briefMd, 'tur', t));
  // Yalnız Yayın hedefi yazılır; Platform ve Süre satırlarını sunucu, yalnız boşsa, kayıtta doldurur. Yazılan metne dokunulmaz.
  const pickHedef = (h: string) => onChange(setBriefLine(briefMd, 'yayin', h));

  const kayitli = sosyalProfil && (sosyalProfil.hedef ?? '') === hedef ? sosyalProfil : null;
  const profil = kayitli ?? (profiller ? profilSec(profiller, hedef) : null);

  return (
    <div className="brief-field wide tur-secici">
      <div className="brief-label-row"><span id="brief-tur-etiket" className="field-label">Tür</span></div>
      <div className="chip-row" role="group" aria-labelledby="brief-tur-etiket">
        {TUR_SECENEKLERI.map((t) => (
          <button key={t} type="button" className={`chip ${secili === t ? 'on' : ''}`} aria-pressed={secili === t} onClick={() => pickTur(t)}>{t}</button>
        ))}
      </div>
      {secili === '' && <span className="hint">Kayıtlı tür: &quot;{kayitliTur}&quot; (listede yok). Bir çip seçerseniz değişir.</span>}
      {sosyal && (
        <div className="brief-field">
          <label htmlFor="brief-yayin">Yayın hedefi</label>
          <Select id="brief-yayin" className="input-field" value={hedef} onChange={(v) => pickHedef(v)}>
            <option value="">Seçin</option>
            {YAYIN_HEDEFLERI.map((h) => <option key={h} value={h}>{h}</option>)}
            {hedef && !(YAYIN_HEDEFLERI as readonly string[]).includes(hedef) && <option value={hedef}>{hedef}</option>}
          </Select>
          <span className="hint">Yayın hedefi yeterli: en-boy, süre ve güvenli alan kaydedince otomatik ayarlanır. Yazdığınız metne dokunulmaz.</span>
          <SosyalOlculer profil={profil} durum={sosyalDurum} durumUyari={sosyalDurumUyari} />
        </div>
      )}
    </div>
  );
}

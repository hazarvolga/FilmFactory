import { useEffect, useState } from 'react';
import { YOL_ETIKET, type SkeletonInfo } from '../../lib/cast';
import { Select } from '../ui/Select';

const ETIKET: Record<string, string> = {
  direk_sayisi: 'Direk sayısı', top_sirasi: 'Top sırası', top_adedi: 'Sıra başına top deliği', kic_fener: 'Kıç feneri',
  seren_sayisi: 'Seren sayısı (kare yelken)', kic_pencere: 'Kıç penceresi', boy_en_orani_x10: 'Boy/en oranı (×10)',
};

interface Props {
  info: SkeletonInfo;
  kilit: boolean;
  onYol: (yol: string) => void;
  onParam: (param: Record<string, number | string>) => void;
}

/** Referans yolu (iskelet / sahne / pano) ve iskelet parametreleri: otomatik karar görünür, tek tıkla değiştirilir. */
export function SkeletonPanel({ info, kilit, onYol, onParam }: Props) {
  const [param, setParam] = useState(info.param);
  useEffect(() => setParam(info.param), [info.param]);
  const dirty = JSON.stringify(param) !== JSON.stringify(info.param);
  const iskeletDusecek = !info.hazir.ok && (info.referans_yolu === 'otomatik' || info.referans_yolu === 'iskelet');
  return (
    <div className="struct-card skeleton-panel">
      <strong>Referans yolu</strong>
      <span className="hint">{info.aile}: yapı (direk, seren, ratline, top sırası, kıç) kodla kurulur, görsel model yalnız boyar. İnternet gerekmez.</span>
      <Select className="input-field" aria-label="Referans yolu" value={info.referans_yolu} disabled={kilit} onChange={(v) => onYol(v)}>
        {Object.entries(YOL_ETIKET).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
      </Select>
      {iskeletDusecek && <p className="hint warn-text">İskelet şu an kullanılamıyor ({info.hazir.neden}); sahne karesine düşer.</p>}
      <div className="skeleton-params">
        {Object.entries(info.sinirlar).map(([ad, [alt, ust]]) => (
          <label key={ad} className="skeleton-param">
            <span>{ETIKET[ad] || ad} <span className="hint">({alt}–{ust})</span></span>
            <input className="input-field" type="number" min={alt} max={ust} value={Number(param[ad] ?? alt)} disabled={kilit}
              aria-label={ETIKET[ad] || ad} onChange={(e) => setParam({ ...param, [ad]: Number(e.target.value) })} />
          </label>
        ))}
      </div>
      <div className="cast-actions">
        <button className="btn btn-sm" disabled={kilit || !dirty} onClick={() => onParam(param)}>İskelet parametrelerini kaydet</button>
      </div>
    </div>
  );
}

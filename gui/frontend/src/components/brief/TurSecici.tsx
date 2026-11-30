import {
  briefDegeri, SOSYAL_MEDYA, TUR_SECENEKLERI, YAYIN_HEDEFLERI, DIKEY_ENBOY, hedefPlatformMetni, setBriefLine, turSecimi, type TurAd,
} from '../../lib/briefTemel';
import { parseBrief, serializeBrief } from '../../lib/brief';

interface Props {
  briefMd: string;
  onChange: (md: string) => void;
}

/** Tür çipleri (+ yalnız "Sosyal medya" için Yayın hedefi). Tür satırı, yönetmen bir şey seçene kadar brief'e yazılmaz. */
export function TurSecici({ briefMd, onChange }: Props) {
  const secili = turSecimi(briefMd);
  const kayitliTur = briefDegeri(briefMd, 'tur').trim();
  const hedef = briefDegeri(briefMd, 'yayin').trim();

  const pickTur = (t: TurAd) => onChange(setBriefLine(briefMd, 'tur', t));

  /** Yayın hedefini yazar ve 9:16 platform metnini önerir; dolu ve dikey olmayan platform satırı onaysız ezilmez. */
  const pickHedef = (h: string) => {
    let md = setBriefLine(briefMd, 'yayin', h);
    if (h) {
      const platform = parseBrief(md).find((r) => r.key === 'platform');
      const oneri = hedefPlatformMetni(h);
      const mevcut = platform?.value.trim() ?? '';
      if (platform && mevcut !== oneri) {
        const ezilir = mevcut !== '' && !mevcut.includes(DIKEY_ENBOY);
        const onay = !ezilir || window.confirm(`Platform ve en-boy satırında "${mevcut}" yazıyor. "${oneri}" ile değiştirilsin mi? (İptal: dokunulmaz)`);
        if (onay) md = serializeBrief(md, { [platform.index]: oneri });
      }
    }
    onChange(md);
  };

  return (
    <div className="brief-field wide tur-secici">
      <div className="brief-label-row"><span id="brief-tur-etiket" className="field-label">Tür</span></div>
      <div className="chip-row" role="group" aria-labelledby="brief-tur-etiket">
        {TUR_SECENEKLERI.map((t) => (
          <button key={t} type="button" className={`chip ${secili === t ? 'on' : ''}`} aria-pressed={secili === t} onClick={() => pickTur(t)}>{t}</button>
        ))}
      </div>
      {secili === '' && <span className="hint">Kayıtlı tür: &quot;{kayitliTur}&quot; (listede yok). Bir çip seçerseniz değişir.</span>}
      {secili === SOSYAL_MEDYA && (
        <div className="brief-field">
          <label htmlFor="brief-yayin">Yayın hedefi</label>
          <select id="brief-yayin" className="input-field" value={hedef} onChange={(e) => pickHedef(e.target.value)}>
            <option value="">Seçin</option>
            {YAYIN_HEDEFLERI.map((h) => <option key={h} value={h}>{h}</option>)}
            {hedef && !(YAYIN_HEDEFLERI as readonly string[]).includes(hedef) && <option value={hedef}>{hedef}</option>}
          </select>
          <span className="hint">Seçince Platform ve en-boy için {DIKEY_ENBOY} önerilir; sonra düzenleyebilirsiniz.</span>
        </div>
      )}
    </div>
  );
}

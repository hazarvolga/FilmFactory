import { Fragment } from 'react';
import type { KolonIcerigi, KolonSatiri } from './kolonTipleri';

interface Props {
  icerik: KolonIcerigi;
  /** Verilmezse "Çekmecede aç" çizilmez. İkinci argüman: odağın döneceği düğme. */
  onPlan?: (planId: string, acan: HTMLElement | null) => void;
  onAdim?: (adimId: string) => void;
}

const ISARET: Record<string, string> = { ok: '✓', uyari: '▲', eksik: '○', bilgi: 'i' };
const DURUM_ADI: Record<string, string> = { ok: 'tamam', uyari: 'uyarı', eksik: 'eksik', bilgi: 'bilgi' };

function Satir({ s, onPlan, onAdim }: { s: KolonSatiri } & Omit<Props, 'icerik'>) {
  return (
    <li className={`akis-uk-satir${s.durum ? ` d-${s.durum}` : ''}`}>
      {s.durum && (
        <span className="akis-uk-isaret" aria-label={DURUM_ADI[s.durum]} title={DURUM_ADI[s.durum]}>{ISARET[s.durum]}</span>
      )}
      <span className="akis-uk-metin">
        <span className="akis-uk-etiket">{s.etiket}</span>
        {s.deger && <span className="akis-uk-deger">{s.deger}</span>}
      </span>
      {s.planId && onPlan && (
        <button type="button" className="akis-uk-bag" aria-label={`Çekmecede aç: ${s.planId}`}
          onClick={(e) => onPlan(s.planId as string, e.currentTarget)}>Çekmecede aç</button>
      )}
      {s.adimId && onAdim && (
        <button type="button" className="akis-uk-bag" aria-label={`Git: ${s.etiket}`}
          onClick={() => onAdim(s.adimId as string)}>Git</button>
      )}
    </li>
  );
}

function Bos({ icerik, onAdim }: Pick<Props, 'icerik' | 'onAdim'>) {
  const h = icerik.bosHedef;
  return (
    <p className="akis-uk-bos">
      {icerik.bos}
      {h && onAdim && (
        <button type="button" className="akis-uk-bag akis-uk-bos-git" onClick={() => onAdim(h.id)}>{h.ad} adımına git</button>
      )}
    </p>
  );
}

/** Yan kolonun salt okunur listesi: her satır bir `<li>`; gezinme düğmeleri dışında yazan eylem yok. */
export function KolonListesi({ icerik, onPlan, onAdim }: Props) {
  return (
    <div className="akis-uk-liste">
      <h4 className="akis-uk-altbaslik">{icerik.baslik}</h4>
      {icerik.satirlar.length === 0 ? <Bos icerik={icerik} onAdim={onAdim} /> : (
        <ul>
          {icerik.satirlar.map((s, i) => (
            <Fragment key={s.id}>
              {s.bolum && s.bolum !== icerik.satirlar[i - 1]?.bolum && <li className="akis-uk-bolum" role="presentation">{s.bolum}</li>}
              <Satir s={s} onPlan={onPlan} onAdim={onAdim} />
            </Fragment>
          ))}
        </ul>
      )}
    </div>
  );
}

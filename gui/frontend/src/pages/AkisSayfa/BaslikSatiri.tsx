import { sayfaDurumEtiketi } from '../../lib/akisSayfa';
import type { BirlesikAdim } from './adimModeli';

interface Props {
  adim: BirlesikAdim;
  sira: number;
  toplam: number;
  simdiMi: boolean;
}

/** Menünün altında tek satır, üç sütun: adım adı · açıklama · "Şimdi · adım n/8" (üretimde "<durum> · adım n/16"). */
export function BaslikSatiri({ adim, sira, toplam, simdiMi }: Props) {
  const h = adim.hazirlik;
  if (h) {
    const etiket = simdiMi ? 'Şimdi' : sayfaDurumEtiketi(h.durum);
    return (
      <section className="akis-baslik" data-testid="akis-baslik" aria-live="polite">
        <h2 className="akis-baslik-ad">{h.ad}</h2>
        <p className="akis-baslik-aciklama">{h.aciklama}</p>
        <p className={`akis-baslik-durum d-${h.durum}`}>{etiket} · adım {sira}/{toplam}</p>
      </section>
    );
  }
  const u = adim.uretim;
  return (
    <section className="akis-baslik" data-testid="akis-baslik" aria-live="polite">
      <h2 className="akis-baslik-ad">{adim.ad}</h2>
      <p className="akis-baslik-aciklama">{u?.ozet ?? ''}</p>
      <p className={`akis-baslik-durum u-${u?.durum ?? 'bilinmiyor'}`}>{u?.etiket ? `${u.etiket} · ` : ''}adım {sira}/{toplam}</p>
    </section>
  );
}

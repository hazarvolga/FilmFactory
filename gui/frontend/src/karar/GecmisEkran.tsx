import type { JSX } from 'react';
import type { KayitSatiri, OmurgaAdim } from './api';

const BITMIS_DURUMLAR = new Set(['gecti', 'onayli', 'uygulanmaz']);

export function GecmisEkran({
  no,
  ad,
  adimlar,
  gecmis,
  uyarilar,
  gonderiliyor,
  onDon,
  onDegistir,
}: {
  no: number;
  ad: string;
  adimlar: OmurgaAdim[];
  gecmis: KayitSatiri[];
  uyarilar: KayitSatiri[];
  gonderiliyor?: boolean;
  onDon: () => void;
  onDegistir: (ilkAdim: string) => void;
}): JSX.Element {
  const ekranAdimlari = adimlar.filter((a) => a.ekran === no);
  const ilkAdim = ekranAdimlari[0]?.id ?? '';

  return (
    <section>
      <h2>{ad}</h2>
      <p className="sub">
        Bu ekran tamamlandı. Değiştirirseniz sonraki adımlar bayat olur ve pilot
        buradan yeniden ilerler.
      </p>
      <ul className="adimlar">
        {ekranAdimlari.map((a) => {
          const karar = gecmis.find((g) => g.adim === a.id);
          const uyari = uyarilar.find((u) => u.adim === a.id);

          let metin: string;
          let sinif = 'muted';

          if (karar) {
            if (karar.kaynak === 'otomatik') {
              metin = `Pilot, ${karar.soz ?? karar.ad ?? 'otomatik geçti'}`;
            } else {
              metin = `Kararınız: ${karar.soz ?? karar.ad ?? 'onaylandı'}`;
            }
          } else if (uyari) {
            metin = uyari.metin ?? uyari.soz ?? uyari.ad ?? 'Uyarı';
            sinif = 'bad';
          } else if (BITMIS_DURUMLAR.has(a.durum)) {
            metin = 'Tamam';
          } else {
            metin = a.neden ?? 'Bekliyor';
          }

          return (
            <li key={a.id}>
              <span>{a.ad}</span>
              <span className={sinif}>{metin}</span>
            </li>
          );
        })}
      </ul>
      <div className="row">
        <button
          className="btn main"
          type="button"
          disabled={gonderiliyor}
          onClick={onDon}
        >
          Pilota dön
        </button>
        <button
          className="btn"
          type="button"
          disabled={gonderiliyor || !ilkAdim}
          onClick={() => {
            if (ilkAdim) onDegistir(ilkAdim);
          }}
        >
          Değiştir
        </button>
      </div>
    </section>
  );
}

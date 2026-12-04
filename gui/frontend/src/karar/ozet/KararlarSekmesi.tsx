import type { JSX } from 'react';
import type { KararKipi, OlayAdi, PilotYaniti } from '../api';
import { PilotKontrolu } from '../PilotKontrolu';

export function KararlarSekmesi({
  veri,
  gonderiliyor,
  onGonder,
}: {
  veri: PilotYaniti;
  gonderiliyor: boolean;
  onGonder: (ad: OlayAdi, veri?: Record<string, unknown>) => Promise<boolean>;
}): JSX.Element {
  const { pilot, omurga } = veri;
  return (
    <div className="hub-ozet-kararlar">
      <PilotKontrolu
        kip={omurga.kip}
        durum={pilot.durum}
        gonderiliyor={gonderiliyor}
        onKipDegistir={(yeniKip: KararKipi) => void onGonder('kip_sec', { kip: yeniKip })}
        onOlay={(ad) => void onGonder(ad)}
      />
      {pilot.durum === 'bekliyor' && pilot.bekleme_nedeni ? (
        <p role="status" className="hub-ozet-hata">{pilot.bekleme_nedeni}</p>
      ) : null}
      <section aria-label="Uyarılar">
        <h3>Uyarılar</h3>
        {pilot.uyarilar.length === 0 ? (
          <p className="hub-ozet-bos">Açık uyarı yok.</p>
        ) : (
          <ul>
            {pilot.uyarilar.map((u, i) => (
              <li key={`${u.adim}-${i}`}>
                <span>{u.metin ?? u.soz ?? u.adim}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section aria-label="Karar günlüğü">
        <h3>Karar günlüğü</h3>
        {pilot.gecmis.length === 0 ? (
          <p className="hub-ozet-bos">Henüz karar kaydı yok.</p>
        ) : (
          <ul>
            {pilot.gecmis.map((g, i) => (
              <li key={`${g.adim}-${i}`}>
                <span>{[g.ad ?? g.adim, g.soz ?? g.metin, g.kaynak].filter(Boolean).join(' · ')}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

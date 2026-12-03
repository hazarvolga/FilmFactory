import type { JSX } from 'react';
import type { Scene } from '../../lib/story';
import { sekanslaraAyir } from '../../pages/AkisSayfa/sekanslar';
import { perdeBasligi } from './hikayeYardimci';

const sn = (x: number) => Math.round(x * 10) / 10;

/** Hikâye > Sekanslar: eski Studio'nun sekans görünümü (Sekans N, perde sırası, sahne süresi, tek perde notu) + Karar Odası sahne özeti. Salt okunur. */
export function SekanslarPaneli({ sahneler }: { sahneler: ReadonlyArray<Scene> }): JSX.Element {
  if (sahneler.length === 0) {
    return (
      <div className="studyo-bolum" aria-label="Perdelere göre sekans özeti">
        <div className="card"><p className="muted">Sekans görünümü için önce senaryo sahneleri oluşturulmalıdır.</p></div>
      </div>
    );
  }
  const sekanslar = sekanslaraAyir(sahneler);
  return (
    <div className="studyo-bolum" aria-label="Perdelere göre sekans özeti">
      {sekanslar.length < 2 && <p className="kucuk muted">Bu filmin sahneleri tek perdede; ayrı sekans ayrımı yok.</p>}
      {sekanslar.map((k) => (
        <section key={k.anahtar || 'yok'} className="card" aria-label={`Sekans ${k.no}`}>
          <div className="panel-baslik alt-bosluk">
            <strong>Sekans {k.no}</strong>
            <span className="chip">
              {perdeBasligi(k.anahtar || undefined)} · {k.sahneler.length} sahne{k.toplamSn > 0 ? ` · ${sn(k.toplamSn)} sn` : ''}
            </span>
          </div>
          <ul className="adimlar">
            {k.sahneler.map((s) => (
              <li key={s.id || `sek-${s.no}`}>
                <span className="mono">#{s.no} · {s.baslik}</span>
                <span className="muted">{[s.mekan, s.saat, s.ozet || s.olay].filter(Boolean).join(' · ') || 'Özet yok'}</span>
                {typeof s.sure_sn === 'number' && <span className="chip">{sn(s.sure_sn)} sn</span>}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

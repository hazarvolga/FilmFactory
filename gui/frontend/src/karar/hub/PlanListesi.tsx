import type { ReactNode } from 'react';
import { KucukGorsel } from './KucukGorsel';
import { Rozet, type RozetDurum } from './Rozet';

export interface PlanSatiri {
  id: string;
  baslik: string;
  altBaslik?: string;
  rozet?: { durum: RozetDurum; metin?: string };
  gorselUrl?: string | null;
  gorselTuru?: 'resim' | 'video';
}

export function PlanListesi({
  baslik,
  satirlar,
  secili,
  onSec,
  bos,
}: {
  baslik?: string;
  satirlar: PlanSatiri[];
  secili: string | null;
  onSec: (id: string) => void;
  bos?: ReactNode;
}) {
  return (
    <div className="hub-planliste">
      {baslik ? <h2 className="hub-planliste__baslik">{baslik}</h2> : null}
      {satirlar.length === 0 ? (
        (bos ?? <p className="hub-ozet-bos">Plan yok</p>)
      ) : (
        <ul role="listbox" aria-label={baslik ?? 'Planlar'}>
          {satirlar.map((s) => (
            <li
              key={s.id}
              role="option"
              aria-selected={s.id === secili}
              tabIndex={0}
              className={`hub-plansatir${s.id === secili ? ' on' : ''}`}
              onClick={() => onSec(s.id)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  onSec(s.id);
                }
              }}
            >
              <KucukGorsel url={s.gorselUrl} tur={s.gorselTuru} alt={s.baslik} />
              <span className="hub-plansatir__metin">
                <strong>{s.baslik}</strong>
                {s.altBaslik ? <small>{s.altBaslik}</small> : null}
                {s.rozet ? <Rozet durum={s.rozet.durum}>{s.rozet.metin}</Rozet> : null}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

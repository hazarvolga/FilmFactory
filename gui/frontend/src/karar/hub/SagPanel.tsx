import { useState, type ReactNode } from 'react';

type Sekme = 'ayrinti' | 'gelismis';

export function SagPanel({
  baslik,
  ayrinti,
  gelismis,
  eylem,
}: {
  baslik?: string;
  ayrinti: ReactNode;
  gelismis?: ReactNode;
  eylem?: ReactNode;
}) {
  const [sekme, setSekme] = useState<Sekme>('ayrinti');
  const gelismisVar = gelismis != null && gelismis !== false;
  const aktif: Sekme = gelismisVar ? sekme : 'ayrinti';
  return (
    <div className="hub-sagpanel">
      {baslik ? <h2 className="hub-sagpanel__baslik">{baslik}</h2> : null}
      {gelismisVar ? (
        <div role="tablist" aria-label="Panel sekmeleri" className="hub-sagpanel__sekmeler">
          {(['ayrinti', 'gelismis'] as const).map((s) => (
            <button
              key={s}
              type="button"
              role="tab"
              aria-selected={aktif === s}
              className={aktif === s ? 'on' : ''}
              onClick={() => setSekme(s)}
            >
              {s === 'ayrinti' ? 'Ayrıntı' : 'Gelişmiş'}
            </button>
          ))}
        </div>
      ) : null}
      <div role="tabpanel" className="hub-sagpanel__icerik">
        {aktif === 'ayrinti' ? ayrinti : gelismis}
      </div>
      {eylem ? <div className="hub-sagpanel__eylem">{eylem}</div> : null}
    </div>
  );
}

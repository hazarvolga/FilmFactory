import type { ReactNode } from 'react';

export function UcKolon({
  sol,
  solBaslik,
  orta,
  ortaBaslik,
  sag,
}: {
  sol?: ReactNode;
  solBaslik?: string;
  orta: ReactNode;
  ortaBaslik?: string;
  sag: ReactNode;
}) {
  return (
    <div className={`hub-uckolon${sol ? '' : ' hub-uckolon--iki'}`}>
      {sol ? (
        <section className="hub-uckolon__sol" role="region" aria-label={solBaslik ?? 'Liste'}>
          {sol}
        </section>
      ) : null}
      <section className="hub-uckolon__orta" role="region" aria-label={ortaBaslik ?? 'Çalışma alanı'}>
        {orta}
      </section>
      <aside className="hub-uckolon__sag" role="region" aria-label="Ayrıntı paneli">
        {sag}
      </aside>
    </div>
  );
}

import type { JSX } from 'react';
import type { EkranDurumu } from './ekranlar';

export function EkranSeridi({
  ekranlar,
  gozdeki,
  onSec,
}: {
  ekranlar: EkranDurumu[];
  gozdeki: number | null;
  onSec: (no: number) => void;
}): JSX.Element {
  return (
    <nav className="bar" aria-label="Ekranlar">
      {ekranlar.map((e) => {
        const simdi = e.durum === 'simdi';
        const sinif =
          gozdeki === e.no ? 'gozde' : e.durum === 'bitti' || e.durum === 'bayat' ? e.durum : undefined;

        return (
          <button
            key={e.no}
            type="button"
            title={e.neden ?? undefined}
            aria-current={simdi ? 'step' : undefined}
            className={sinif}
            onClick={() => onSec(e.no)}
          >
            {e.ad}
            {simdi && (
              <span className="dol" aria-hidden="true">
                <i
                  style={{
                    transform: `scaleX(${Math.max(e.oran, 0.08)})`,
                  }}
                />
              </span>
            )}
          </button>
        );
      })}
    </nav>
  );
}

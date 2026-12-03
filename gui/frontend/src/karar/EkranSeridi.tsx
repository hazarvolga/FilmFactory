import type { JSX } from 'react';
import type { EkranDurumu } from './ekranlar';

export function EkranSeridi({
  ekranlar,
  gozdeki,
  onSec,
  serbestGezinme = false,
}: {
  ekranlar: EkranDurumu[];
  gozdeki: number | null;
  onSec: (no: number) => void;
  serbestGezinme?: boolean;
}): JSX.Element {
  return (
    <nav className="bar" aria-label="Ekranlar">
      {ekranlar.map((e) => {
        const gelecek = e.durum === 'gelecek';
        const kilitli = gelecek && !serbestGezinme;
        const simdi = e.durum === 'simdi';
        const sinif =
          gozdeki === e.no ? 'gozde' : e.durum === 'bitti' ? 'bitti' : undefined;

        return (
          <button
            key={e.no}
            type="button"
            disabled={kilitli}
            title={kilitli ? (e.neden ?? undefined) : undefined}
            aria-current={simdi ? 'step' : undefined}
            className={sinif}
            onClick={() => {
              if (!kilitli) onSec(e.no);
            }}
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

import type { JSX } from 'react';

export function SecimKartlari<T extends string>({
  etiket,
  secenekler,
  secili,
  kapali,
  onSec,
}: {
  etiket: string;
  secenekler: { deger: T; ad: string }[];
  secili: T;
  kapali?: boolean;
  onSec: (d: T) => void;
}): JSX.Element {
  return (
    <div className="secenek" role="radiogroup" aria-label={etiket}>
      {secenekler.map((s) => (
        <button
          key={s.deger}
          type="button"
          className="pick"
          role="radio"
          aria-checked={secili === s.deger}
          disabled={kapali}
          onClick={() => {
            if (!kapali) onSec(s.deger);
          }}
        >
          <div className="cap">
            <div className="name">{s.ad}</div>
          </div>
        </button>
      ))}
    </div>
  );
}

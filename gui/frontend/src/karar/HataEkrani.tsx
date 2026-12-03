import type { JSX } from 'react';
import type { OmurgaAdim } from './api';

export function HataEkrani({
  adim,
  neden,
  gonderiliyor,
  onYenidenDene,
}: {
  adim: OmurgaAdim;
  neden: string;
  gonderiliyor?: boolean;
  onYenidenDene: () => void;
}): JSX.Element {
  return (
    <section>
      <h2>{adim.ad}</h2>
      <p className="sub bad">{neden}</p>
      <div className="row">
        <button
          className="btn main"
          type="button"
          disabled={gonderiliyor}
          onClick={onYenidenDene}
        >
          Yeniden dene
        </button>
      </div>
    </section>
  );
}

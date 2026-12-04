import type { JSX } from 'react';

export function SakinDurum({
  baslik,
  alt,
}: {
  baslik: string;
  alt: string;
}): JSX.Element {
  return (
    <div className="calm">
      <div className="spin" aria-hidden="true" />
      <p className="t">{baslik}</p>
      <p className="muted" style={{ margin: 0 }}>
        {alt}
      </p>
    </div>
  );
}

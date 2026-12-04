import type { JSX } from 'react';
import type { ProjeOzeti } from './api';

/** Brief eksigi uyaridir (engel degil); H3 lisans kapisi sert kalir. */
export function ProjeKapiNotu({ proje }: { proje: Pick<ProjeOzeti, 'brief_gate_error' | 'h3_gate_error'> }): JSX.Element | null {
  const { brief_gate_error: brief, h3_gate_error: h3 } = proje;
  if (!brief && !h3) return null;
  return (
    <>
      {brief && <div className="kucuk uyari-metin">{brief}</div>}
      {h3 && <div className="kucuk bad">{h3}</div>}
    </>
  );
}

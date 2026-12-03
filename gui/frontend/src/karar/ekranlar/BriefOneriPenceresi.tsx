import { useEffect, useId } from 'react';
import type { OneriCakismasi } from './briefTaslak';

/** Senaryodan gelen öneri yönetmenin yazdığı bir alanla çakışınca açılır: açık onay olmadan hiçbir alan ezilmez. */
export function BriefOneriPenceresi({ cakismalar, onKoru, onDegistir }: {
  cakismalar: OneriCakismasi[];
  onKoru: () => void;
  onDegistir: () => void;
}) {
  const baslikId = useId();
  useEffect(() => {
    const tus = (e: KeyboardEvent) => { if (e.key === 'Escape') { e.preventDefault(); onKoru(); } };
    window.addEventListener('keydown', tus);
    return () => window.removeEventListener('keydown', tus);
  }, [onKoru]);
  return (
    <div className="modal-ortu">
      <div className="modal-kutu" role="dialog" aria-modal="true" aria-labelledby={baslikId}>
        <h3 id={baslikId}>Senaryodan gelen öneriler</h3>
        <p className="muted">
          Şu alanlarda sizin yazdığınız metin var. Mevcut metinlerinizi koruyabilir veya önerilenlerle değiştirebilirsiniz.
        </p>
        <ul>
          {cakismalar.map((c) => (
            <li key={c.anahtar}>
              <strong>{c.etiket}</strong>
              <div>Sizin: <span>{c.mevcut}</span></div>
              <div>Önerilen: <span>{c.onerilen}</span></div>
            </li>
          ))}
        </ul>
        <div className="row">
          <button type="button" className="btn main" autoFocus onClick={onKoru}>Mevcutları koru</button>
          <button type="button" className="btn" onClick={onDegistir}>Önerilerle değiştir</button>
        </div>
      </div>
    </div>
  );
}

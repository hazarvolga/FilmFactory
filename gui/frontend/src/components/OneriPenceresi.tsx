import { useEffect, useId } from 'react';

export interface OneriCakisma {
  etiket: string;
  mevcut: string;
  onerilen: string;
}

interface Props {
  acik: boolean;
  baslik: string;
  aciklama: string;
  cakismalar?: ReadonlyArray<OneriCakisma>;
  koruEtiket?: string;
  degistirEtiket?: string;
  onKoru: () => void;
  onDegistir: () => void;
}

/** Stüdyo koyu temasına uygun öneri onay penceresi (tarayıcı varsayılanı window.confirm yerine). */
export function OneriPenceresi({
  acik,
  baslik,
  aciklama,
  cakismalar = [],
  koruEtiket = 'Mevcutları koru',
  degistirEtiket = 'Önerilerle değiştir',
  onKoru,
  onDegistir,
}: Props) {
  const baslikId = useId();
  useEffect(() => {
    if (!acik) return undefined;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onKoru();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [acik, onKoru]);

  if (!acik) return null;

  return (
    <div
      className="oneri-modal-arka"
      role="dialog"
      aria-modal="true"
      aria-labelledby={baslikId}
      onClick={(e) => {
        if (e.target === e.currentTarget) onKoru();
      }}
    >
      <div className="oneri-modal-kart">
        <div className="oneri-modal-ust">
          <h3 id={baslikId} className="oneri-modal-baslik">{baslik}</h3>
          <p className="oneri-modal-aciklama">{aciklama}</p>
        </div>
        {cakismalar.length > 0 && (
          <div className="oneri-modal-liste">
            {cakismalar.map((c, i) => (
              <div key={`${c.etiket}-${i}`} className="oneri-modal-satir">
                <span className="oneri-modal-etiket">{c.etiket}</span>
                <div className="oneri-modal-fark">
                  <div className="oneri-modal-eski">
                    <span className="oneri-modal-rozet">Mevcut</span>
                    <span>{c.mevcut}</span>
                  </div>
                  <div className="oneri-modal-yeni">
                    <span className="oneri-modal-rozet yeni">Önerilen</span>
                    <span>{c.onerilen}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
        <div className="oneri-modal-eylem">
          <button type="button" className="btn" onClick={onKoru}>{koruEtiket}</button>
          <button type="button" className="btn btn-primary" onClick={onDegistir}>{degistirEtiket}</button>
        </div>
      </div>
    </div>
  );
}

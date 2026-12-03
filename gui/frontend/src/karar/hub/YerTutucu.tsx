export interface YerTutucuEylem {
  etiket: string;
  onClick: () => void;
  devreDisi?: boolean;
}

export function YerTutucu({
  baslik,
  aciklama,
  eylem,
  oran = '16/9',
}: {
  baslik: string;
  aciklama?: string;
  eylem?: YerTutucuEylem;
  oran?: '16/9' | '4/3' | '1/1';
}) {
  return (
    <div className="hub-yertutucu" style={{ aspectRatio: oran }}>
      <strong className="hub-yertutucu__baslik">{baslik}</strong>
      {aciklama ? <p className="hub-yertutucu__aciklama">{aciklama}</p> : null}
      {eylem ? (
        <button type="button" className="btn" onClick={eylem.onClick} disabled={eylem.devreDisi}>
          {eylem.etiket}
        </button>
      ) : null}
    </div>
  );
}

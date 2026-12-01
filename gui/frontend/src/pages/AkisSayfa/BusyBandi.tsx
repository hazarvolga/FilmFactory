interface Props {
  etiket: string;
  sn: number;
  onYenile: () => void;
}

/** GPU meşgul (409) bandı: zamanlayıcı ve otomatik yeniden deneme yok; yenileme yalnız tıklamayla. */
export function BusyBandi({ etiket, sn, onYenile }: Props) {
  return (
    <div className="akis-serit s-eskimis" role="status" aria-label="GPU meşgul">
      <p>GPU meşgul: {etiket}, {sn} sn.</p>
      <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={onYenile}>Yenile</button>
    </div>
  );
}

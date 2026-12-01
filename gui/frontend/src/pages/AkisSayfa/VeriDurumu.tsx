interface Props {
  tekrarDeniyor: boolean;
  hata: string | null;
  yukleniyor: boolean;
  bos: boolean;
  onTekrarDene: () => void;
}

/** Akış verisi yokken (yükleniyor, hata, boş) sayfanın yerini tutan ileti. */
export function VeriDurumu({ tekrarDeniyor, hata, yukleniyor, bos, onTekrarDene }: Props) {
  if (bos) return <div className="akis-sayfa akis-sayfa-ileti"><p>Bu film için akış adımı bulunamadı.</p></div>;
  if (tekrarDeniyor) {
    return (
      <div className="akis-sayfa akis-sayfa-ileti">
        <p role="status">Yükleniyor…</p>
        <button type="button" className="akis-dugme" disabled>Yeniden dene</button>
      </div>
    );
  }
  if (hata && !yukleniyor) {
    return (
      <div className="akis-sayfa akis-sayfa-ileti">
        <p className="akis-hata" role="alert">Akış yüklenemedi: {hata}</p>
        <button type="button" className="akis-dugme" onClick={onTekrarDene}>Yeniden dene</button>
      </div>
    );
  }
  return <div className="akis-sayfa akis-sayfa-ileti"><p role="status">Akış yükleniyor…</p></div>;
}

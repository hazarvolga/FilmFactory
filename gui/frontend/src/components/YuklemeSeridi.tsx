interface Props {
  /** İlk veri henüz gelmedi (ve hata yok). */
  yukleniyor: boolean;
  /** İlk ya da yenileme okuması başarısız: kalıcı şerit (bildirim 4 sn'de kaybolur, bu kalır). */
  hata: string | null;
  onTekrar: () => void;
}

/** Üretim ekranlarının ortak ilk yükleme ve kalıcı okuma hatası şeridi. */
export function YuklemeSeridi({ yukleniyor, hata, onTekrar }: Props) {
  if (hata) {
    return (
      <div className="banner-warn" role="alert">
        <span>Veri okunamadı: {hata}</span>
        <button type="button" className="btn btn-sm" onClick={onTekrar}>Yeniden dene</button>
      </div>
    );
  }
  if (yukleniyor) return <p role="status" className="muted">Yükleniyor…</p>;
  return null;
}

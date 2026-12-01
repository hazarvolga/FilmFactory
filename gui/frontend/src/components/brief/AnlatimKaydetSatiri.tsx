interface Props {
  /** "Kaydedildi · 14:05", "Değişiklik yok" ya da boş. */
  durum: string;
  kaydediliyor: boolean;
  bos: boolean;
  onKaydet: () => void;
}

/** Anlatım kutusunun yanındaki Kaydet düğmesi ve görünür kayıt durumu. */
export function AnlatimKaydetSatiri({ durum, kaydediliyor, bos, onKaydet }: Props) {
  return (
    <>
      <button type="button" className="btn btn-sm" disabled={kaydediliyor || bos} onClick={onKaydet}>
        {kaydediliyor ? 'Kaydediliyor...' : 'Kaydet'}
      </button>
      {durum && <span className="hint mono" role="status">{durum}</span>}
    </>
  );
}

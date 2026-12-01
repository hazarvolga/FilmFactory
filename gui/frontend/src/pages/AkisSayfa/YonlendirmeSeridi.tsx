interface Props {
  metin: string;
  oncekiId: string | null;
  oncekiAd: string | null;
  onGeriDon: (id: string) => void;
}

/** Eylem sonrası otomatik ilerlemeyi bildiren şerit; "Geri dön" önceki adımı yeniden seçer. */
export function YonlendirmeSeridi({ metin, oncekiId, oncekiAd, onGeriDon }: Props) {
  return (
    <div className="akis-serit s-yapildi akis-yonlendirme" role="status" data-testid="akis-yonlendirme">
      <p>{metin}</p>
      {oncekiId && (
        <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => onGeriDon(oncekiId)}>
          Geri dön: {oncekiAd}
        </button>
      )}
    </div>
  );
}
